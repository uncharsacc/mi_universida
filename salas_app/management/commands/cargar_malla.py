#!/usr/bin/env python3
"""
Convierte XLSX de malla en formato DIAGRAMA VISUAL (shapes + conectores)
a CSV estándar: Codigo;Nombre;Area;Nivel;Requisitos
REUTILIZA códigos canónicos de la BD (catálogo global de asignaturas).

Usage: python manage.py cargar_malla <archivo.xlsx> [salida.csv]
"""
import zipfile
import xml.etree.ElementTree as ET
import csv
import sys
import os
from collections import defaultdict

from django.core.management.base import BaseCommand
from salas_app.models import Asignatura, AreaAsignatura


NS = {
    'xdr': 'http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing',
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
}


def normalizar_nombre(texto):
    """Normaliza nombre para comparación: uppercase, sin espacios extra, sin puntos finales"""
    return ' '.join(texto.upper().replace('.', '').split())


def cargar_catalogo_bd():
    """Carga catálogo global: nombre_normalizado -> {codigo, id, nivel}"""
    catalogo = {}
    for a in Asignatura.objects.all().only('codigo', 'nombre', 'nivel', 'id_asignatura'):
        key = normalizar_nombre(a.nombre)
        catalogo[key] = {'codigo': a.codigo, 'id': a.id_asignatura, 'nivel': a.nivel}
    print(f"Catálogo BD: {len(catalogo)} asignaturas")
    return catalogo


def gen_codigo_nuevo(texto, codigos_existentes):
    words = [w for w in texto.split() if len(w) > 2]
    base = ''.join(w[0] for w in words if w[0].isupper()).upper()
    if len(base) < 3:
        base = ''.join(w[0] for w in words[:3]).upper()
    if len(base) < 3:
        base = texto[:6].upper().replace(' ', '').replace('.', '')
    codigo = base[:8]
    c = 1
    orig = codigo
    while codigo in codigos_existentes:
        codigo = f"{orig[:6]}{c}"
        c += 1
    return codigo


class Command(BaseCommand):
    help = 'Parse XLSX visual diagram to CSV (Codigo;Nombre;Area;Nivel;Requisitos)'

    def add_arguments(self, parser):
        parser.add_argument('xlsx_path', type=str, help='Input XLSX file')
        parser.add_argument('csv_path', nargs='?', type=str, help='Output CSV file (optional)')

    def handle(self, *args, **options):
        xlsx_path = options['xlsx_path']
        csv_path = options['csv_path'] or xlsx_path.replace('.xlsx', '.csv')

        if not os.path.exists(xlsx_path):
            self.stdout.write(self.style.ERROR(f"Archivo no encontrado: {xlsx_path}"))
            return

        self.stdout.write(self.style.NOTICE(f"=== PARSING XLSX: {xlsx_path} ===\n"))

        catalogo_bd = cargar_catalogo_bd()
        codigos_usados = set(c['codigo'] for c in catalogo_bd.values())

        with zipfile.ZipFile(xlsx_path, 'r') as z:
            drawing_xml = z.read('xl/drawings/drawing1.xml')
            root = ET.fromstring(drawing_xml)

            # 1. Extraer shapes
            shapes = {}
            for sp in root.findall('.//xdr:sp', NS):
                nvsp = sp.find('xdr:nvSpPr', NS)
                shape_id = ''
                if nvsp is not None:
                    cnvpr = nvsp.find('xdr:cNvPr', NS)
                    if cnvpr is not None:
                        shape_id = cnvpr.get('id', '')

                text = ''
                txbody = sp.find('xdr:txBody', NS)
                if txbody is not None:
                    for p in txbody.findall('.//a:p', NS):
                        for r in p.findall('.//a:r', NS):
                            t = r.find('a:t', NS)
                            if t is not None and t.text:
                                text += t.text
                text = text.strip()

                xfrm = sp.find('.//a:xfrm', NS)
                x = y = cx = cy = 0
                if xfrm is not None:
                    off = xfrm.find('a:off', NS)
                    ext = xfrm.find('a:ext', NS)
                    if off is not None:
                        x = int(off.get('x', 0))
                        y = int(off.get('y', 0))
                    if ext is not None:
                        cx = int(ext.get('cx', 0))
                        cy = int(ext.get('cy', 0))

                if text and shape_id:
                    shapes[shape_id] = {
                        'id': shape_id, 'text': text,
                        'x': x, 'y': y, 'cx': cx, 'cy': cy,
                        'center_x': x + cx // 2, 'center_y': y + cy // 2
                    }

            # 2. Mapear semestre
            sem_cols = {1: 3245981, 2: 5391068, 3: 7470693, 4: 9613443, 5: 11772818,
                        6: 14048235, 7: 16307402, 8: 18318236, 9: 20546027, 10: 22495628}
            for shp in shapes.values():
                shp['semestre'] = min(sem_cols.keys(), key=lambda s: abs(shp['center_x'] - sem_cols[s]))

            # 3. Conectores horizontales
            connectors = []
            for cxn in root.findall('.//xdr:cxnSp', NS):
                xfrm = cxn.find('.//a:xfrm', NS)
                if xfrm is not None:
                    off = xfrm.find('a:off', NS)
                    ext = xfrm.find('a:ext', NS)
                    x = int(off.get('x', 0)) if off is not None else 0
                    y = int(off.get('y', 0)) if off is not None else 0
                    cx = int(ext.get('cx', 0)) if ext is not None else 0
                    cy = int(ext.get('cy', 0)) if ext is not None else 0
                    if cy < cx:
                        connectors.append({'x': x, 'y': y, 'cx': cx, 'cy': cy,
                                           'x2': x + cx, 'y2': y + cy})

            # 4. Prereqs por proximidad
            def find_nearest(px, py, max_dist=1200000):
                best, best_d = None, max_dist
                for shp in shapes.values():
                    dx = shp['center_x'] - px
                    dy = shp['center_y'] - py
                    d = (dx*dx + dy*dy)**0.5
                    if d < best_d:
                        best_d, best = d, shp
                return best

            prereq_map = defaultdict(list)  # hija_nombre -> [padre_nombres]
            for conn in connectors:
                left_x, right_x = min(conn['x'], conn['x2']), max(conn['x'], conn['x2'])
                mid_y = (conn['y'] + conn['y2']) // 2
                shp_from = find_nearest(left_x, mid_y)
                shp_to = find_nearest(right_x, mid_y)
                if shp_from and shp_to and shp_from['semestre'] < shp_to['semestre']:
                    prereq_map[shp_to['text']].append(shp_from['text'])

            # 5. ASIGNAR CÓDIGOS CANÓNICOS
            text_to_codigo = {}
            text_to_info = {}

            for shp in shapes.values():
                nombre = shp['text']
                key = normalizar_nombre(nombre)

                if key in catalogo_bd:
                    info = catalogo_bd[key]
                    codigo = info['codigo']
                    nivel = info['nivel']
                    es_nuevo = False
                    self.stdout.write(f"  REUSE: {nombre} -> {codigo}")
                else:
                    codigo = gen_codigo_nuevo(nombre, codigos_usados)
                    codigos_usados.add(codigo)
                    nivel = shp['semestre']
                    es_nuevo = True
                    catalogo_bd[key] = {'codigo': codigo, 'id': None, 'nivel': nivel}
                    self.stdout.write(f"  NEW:   {nombre} -> {codigo}")

                text_to_codigo[nombre] = codigo
                text_to_info[nombre] = {'codigo': codigo, 'nivel': nivel, 'es_nuevo': es_nuevo}
                shp['codigo'] = codigo

            # 6. Construir filas CSV
            rows = []
            for shp in sorted(shapes.values(), key=lambda s: (s['semestre'], s['text'])):
                codigo = shp['codigo']
                nombre = shp['text']
                area = f"Semestre {shp['semestre']}"
                nivel = shp['semestre']
                reqs_nombres = prereq_map.get(nombre, [])
                reqs_codigos = [text_to_codigo[n] for n in reqs_nombres if n in text_to_codigo]
                reqs = ','.join(reqs_codigos)
                rows.append([codigo, nombre, area, str(nivel), reqs])

            with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f, delimiter=';')
                writer.writerow(['Codigo', 'Nombre', 'Area', 'Nivel', 'Requisitos'])
                writer.writerows(rows)

            self.stdout.write(self.style.SUCCESS(f"\nOK CSV: {csv_path}"))
            self.stdout.write(f"   Asignaturas: {len(rows)}")
            self.stdout.write(f"   Con prereqs: {sum(1 for r in rows if r[4])}")