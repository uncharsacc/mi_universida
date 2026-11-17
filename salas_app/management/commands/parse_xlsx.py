#!/usr/bin/env python3
"""
Parser para XLSX de malla curricular en formato diagrama visual (shapes + conectores).
Extrae asignaturas por semestre e intenta inferir prerrequisitos por proximidad de conectores.
REUTILIZA códigos canónicos de la BD (catálogo global de asignaturas).

Usage: python manage.py parse_xlsx <archivo.xlsx>
"""
import zipfile
import xml.etree.ElementTree as ET
import json
import sys
import os
from collections import defaultdict

from django.core.management.base import BaseCommand
from salas_app.models import Asignatura, AreaAsignatura


# Namespaces
NS_XDR = 'http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing'
NS_A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
NS_R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'

NS = {
    'xdr': NS_XDR,
    'a': NS_A,
    'r': NS_R
}

EMU_PER_CM = 360000
EMU_PER_INCH = 914400


def normalizar_nombre(texto):
    """Normaliza nombre para comparación: uppercase, sin espacios extra, sin puntos finales"""
    return ' '.join(texto.upper().replace('.', '').split())


def cargar_catalogo_bd():
    """
    Carga catálogo global de asignaturas desde BD.
    Retorna: dict {nombre_normalizado: {'codigo': ..., 'id': ..., 'nivel': ...}}
    """
    catalogo = {}
    for a in Asignatura.objects.all().only('codigo', 'nombre', 'nivel', 'id_asignatura'):
        key = normalizar_nombre(a.nombre)
        catalogo[key] = {
            'codigo': a.codigo,
            'id': a.id_asignatura,
            'nivel': a.nivel
        }
    print(f"Catálogo BD cargado: {len(catalogo)} asignaturas únicas")
    return catalogo


def gen_codigo_nuevo(texto, codigos_existentes):
    """Genera código único canónico nuevo (6-8 chars)"""
    words = [w for w in texto.split() if len(w) > 2]
    base = ''.join(w[0] for w in words if w[0].isupper()).upper()
    if len(base) < 3:
        base = ''.join(w[0] for w in words[:3]).upper()
    if len(base) < 3:
        base = texto[:6].upper().replace(' ', '').replace('.', '')

    codigo = base[:8]
    counter = 1
    original = codigo
    while codigo in codigos_existentes:
        codigo = f"{original[:6]}{counter}"
        counter += 1
    return codigo


class Command(BaseCommand):
    help = 'Parse XLSX diagram to extract curriculum (asignaturas + prerrequisitos)'

    def add_arguments(self, parser):
        parser.add_argument('xlsx_path', nargs='?', default='Malla-Ingenieria-Civil-MALLA-2023-REQUISITOS-INDUSTRIAL.xlsx')
        parser.add_argument('--output', '-o', default='malla_iciv_2023_auto.json', help='Output JSON file')

    def handle(self, *args, **options):
        xlsx_path = options['xlsx_path']
        output_file = options['output']

        if not os.path.exists(xlsx_path):
            self.stdout.write(self.style.ERROR(f"Archivo no encontrado: {xlsx_path}"))
            return

        self.stdout.write(self.style.NOTICE(f"=== PARSING XLSX: {xlsx_path} ===\n"))

        # 1. Cargar catálogo desde BD
        catalogo_bd = cargar_catalogo_bd()
        codigos_usados = set(c['codigo'] for c in catalogo_bd.values())

        with zipfile.ZipFile(xlsx_path, 'r') as z:
            drawing_xml = z.read('xl/drawings/drawing1.xml')
            root = ET.fromstring(drawing_xml)

            # 2. Extraer formas (asignaturas)
            shapes = {}
            for sp in root.findall('.//xdr:sp', NS):
                nvsp = sp.find('xdr:nvSpPr', NS)
                shape_id = ''
                if nvsp is not None:
                    cnvpr = nvsp.find('xdr:cNvPr', NS)
                    if cnvpr is not None:
                        shape_id = cnvpr.get('id', '')

                # Texto
                text = ''
                txbody = sp.find('xdr:txBody', NS)
                if txbody is not None:
                    for p in txbody.findall('.//a:p', NS):
                        for r in p.findall('.//a:r', NS):
                            t = r.find('a:t', NS)
                            if t is not None and t.text:
                                text += t.text
                text = text.strip()

                # Posición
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
                        'id': shape_id,
                        'text': text,
                        'x': x, 'y': y, 'cx': cx, 'cy': cy,
                        'center_x': x + cx // 2,
                        'center_y': y + cy // 2
                    }

            self.stdout.write(f"Formas (asignaturas) encontradas: {len(shapes)}")

            # 3. Mapear X a semestre
            sem_cols = {
                1: 3245981, 2: 5391068, 3: 7470693, 4: 9613443, 5: 11772818,
                6: 14048235, 7: 16307402, 8: 18318236, 9: 20546027, 10: 22495628
            }
            for shp in shapes.values():
                best_sem = min(sem_cols.keys(), key=lambda s: abs(shp['center_x'] - sem_cols[s]))
                shp['semestre'] = best_sem

            # 4. Extraer conectores horizontales (prereqs)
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
                    if cy < cx:  # horizontal
                        connectors.append({'x': x, 'y': y, 'cx': cx, 'cy': cy,
                                           'x2': x + cx, 'y2': y + cy})

            self.stdout.write(f"Conectores horizontales: {len(connectors)}")

            # 5. Inferir prerrequisitos por proximidad
            def find_nearest(px, py, max_dist=1200000):
                best, best_d = None, max_dist
                for shp in shapes.values():
                    dx = shp['center_x'] - px
                    dy = shp['center_y'] - py
                    d = (dx*dx + dy*dy)**0.5
                    if d < best_d:
                        best_d, best = d, shp
                return best

            prereqs_nombres = []
            for conn in connectors:
                left_x, right_x = min(conn['x'], conn['x2']), max(conn['x'], conn['x2'])
                mid_y = (conn['y'] + conn['y2']) // 2
                shp_from = find_nearest(left_x, mid_y)
                shp_to = find_nearest(right_x, mid_y)
                if shp_from and shp_to and shp_from['semestre'] < shp_to['semestre']:
                    prereqs_nombres.append({
                        'padre': shp_from['text'],
                        'hija': shp_to['text'],
                        'tipo': 'pre'
                    })

            # Deduplicar
            unique_prereqs = []
            seen = set()
            for p in prereqs_nombres:
                key = (p['padre'], p['hija'])
                if key not in seen:
                    seen.add(key)
                    unique_prereqs.append(p)

            self.stdout.write(f"Prerrequisitos inferidos: {len(unique_prereqs)}")

            # 6. ASIGNAR CÓDIGOS CANÓNICOS (reusar BD o crear nuevo)
            text_to_codigo = {}
            text_to_info = {}  # nombre -> {codigo, nivel, es_nuevo}

            for shp in shapes.values():
                nombre = shp['text']
                key = normalizar_nombre(nombre)

                if key in catalogo_bd:
                    # EXISTE EN BD -> reusar código canónico
                    info = catalogo_bd[key]
                    codigo = info['codigo']
                    nivel = info['nivel']
                    es_nuevo = False
                    self.stdout.write(f"  REUSE: {nombre} -> {codigo} (nivel {nivel})")
                else:
                    # NUEVA -> generar código canónico nuevo
                    codigo = gen_codigo_nuevo(nombre, codigos_usados)
                    codigos_usados.add(codigo)
                    nivel = shp['semestre']
                    es_nuevo = True
                    # Agregar al catálogo para siguiente malla
                    catalogo_bd[key] = {'codigo': codigo, 'id': None, 'nivel': nivel}
                    self.stdout.write(f"  NEW:   {nombre} -> {codigo} (nivel {nivel})")

                text_to_codigo[nombre] = codigo
                text_to_info[nombre] = {'codigo': codigo, 'nivel': nivel, 'es_nuevo': es_nuevo}
                shp['codigo'] = codigo
                shp['nivel_bd'] = nivel

            # 7. Áreas (crear en BD si no existen)
            areas_bd = {a.nombre_area: a for a in AreaAsignatura.objects.all()}
            areas_json = []
            for sem in range(1, 11):
                area_nom = f"Semestre {sem}"
                if area_nom not in areas_bd:
                    area_obj = AreaAsignatura.objects.create(nombre_area=area_nom)
                    areas_bd[area_nom] = area_obj
                    self.stdout.write(f"  Nueva área: {area_nom}")
                areas_json.append({'codigo': f'AS{sem}', 'nombre': area_nom})

            # 8. Construir asignaturas JSON
            asignaturas = []
            for shp in shapes.values():
                info = text_to_info[shp['text']]
                asignaturas.append({
                    'codigo': info['codigo'],
                    'nombre': shp['text'],
                    'area': f"Semestre {shp['semestre']}",
                    'semestre': shp['semestre'],
                    'obligatoria': True
                })

            # 9. Convertir prerrequisitos a CÓDIGOS
            prereqs_con_codigos = []
            for p in unique_prereqs:
                padre = p['padre']
                hija = p['hija']
                if padre in text_to_codigo and hija in text_to_codigo:
                    prereqs_con_codigos.append({
                        'padre': text_to_codigo[padre],
                        'hija': text_to_codigo[hija],
                        'tipo': p['tipo']
                    })
                else:
                    self.stdout.write(self.style.WARNING(f"ADVERTENCIA: Prereq omitido: {padre} -> {hija}"))

            result = {
                'malla': {
                    'codigo': 'ICIV-2023',
                    'nombre': 'Ingeniería Civil Industrial 2023',
                    'descripcion': 'Importada desde diagrama visual XLSX'
                },
                'areas': areas_json,
                'asignaturas': asignaturas,
                'prerrequisitos': prereqs_con_codigos
            }

            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

            self.stdout.write(self.style.SUCCESS(f'\nJSON generado: {output_file}'))
            self.stdout.write(f'Asignaturas: {len(result["asignaturas"])}')
            self.stdout.write(f'Prerrequisitos: {len(result["prerrequisitos"])}')

            for sem in range(1, 11):
                asigs = [a for a in result['asignaturas'] if a['semestre'] == sem]
                if asigs:
                    self.stdout.write(f'\nSemestre {sem} ({len(asigs)}):')
                    for a in asigs:
                        self.stdout.write(f'  - {a["codigo"]}: {a["nombre"]}')