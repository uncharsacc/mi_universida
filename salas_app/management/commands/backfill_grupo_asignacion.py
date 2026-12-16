"""
Django management command para backfill de grupo_asignacion en AsignacionesClases existentes.
Agrupa por: nombre_curso base (sin sufijos Teoría/Lab), hoja, profesor, color_hex, id_profesor_asignado.
"""
import uuid
import re
from django.core.management.base import BaseCommand
from django.db import transaction
from salas_app.models import AsignacionesClases


def get_curso_base(nombre_curso):
    """
    Extrae el nombre base del curso eliminando sufijos como '(Teoría)', '(Lab)', '(Teoría)', '(Laboratorio)'.
    """
    # Patrones para remover sufijos comunes - usando caracteres unicode reales
    patrones = [
        r'\s*\(teoría\)\s*$',
        r'\s*\(teoria\)\s*$',
        r'\s*\(lab\)\s*$',
        r'\s*\(laboratorio\)\s*$',
        r'\s*\(teórico\)\s*$',
        r'\s*\(teorico\)\s*$',
    ]
    nombre = nombre_curso.strip()
    for patron in patrones:
        nombre = re.sub(patron, '', nombre, flags=re.IGNORECASE)
    return nombre.strip()


class Command(BaseCommand):
    help = 'Backfill grupo_asignacion para AsignacionesClases existentes agrupando por curso base, hoja, profesor y color'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Solo muestra qué se haría sin guardar cambios',
        )
        parser.add_argument(
            '--limit',
            type=int,
            default=None,
            help='Limitar número de grupos a procesar (para testing)',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        limit = options['limit']

        # Obtener todas las asignaciones SIN grupo_asignacion
        asignaciones_sin_grupo = AsignacionesClases.objects.filter(
            grupo_asignacion__isnull=True
        ).select_related('id_profesor_asignado', 'id_sala', 'hoja')

        total_sin_grupo = asignaciones_sin_grupo.count()
        self.stdout.write(f'Asignaciones sin grupo_asignacion: {total_sin_grupo}')

        if total_sin_grupo == 0:
            self.stdout.write(self.style.SUCCESS('No hay asignaciones sin grupo para procesar'))
            return

        # Agrupar en memoria - incluir asignatura_id para separar mismo nombre, diferente código
        grupos = {}
        for a in asignaciones_sin_grupo:
            curso_base = get_curso_base(a.nombre_curso)
            # Intentar obtener asignatura_id desde el nombre_curso o hoja
            # Como no hay FK directa, usamos nombre_curso + hoja + color como proxy
            # Pero idealmente deberíamos tener asignatura_id en AsignacionesClases
            key = (
                curso_base,
                a.hoja_id,  # usar hoja_id en vez de objeto
                a.nombre_profesor,
                a.color_hex,
                a.id_profesor_asignado_id
            )
            if key not in grupos:
                grupos[key] = []
            grupos[key].append(a)

        # Filtrar solo grupos con 2+ asignaciones (candidatos a teoría+lab)
        grupos_multiples = {k: v for k, v in grupos.items() if len(v) >= 2}

        self.stdout.write(f'Grupos candidatos (2+ asignaciones): {len(grupos_multiples)}')

        if limit:
            items = list(grupos_multiples.items())[:limit]
            grupos_multiples = dict(items)
            self.stdout.write(f'Limitado a {len(grupos_multiples)} grupos por --limit')

        total_actualizados = 0
        for key, asignaciones in grupos_multiples.items():
            curso_base, hoja, profesor, color, prof_id = key
            grupo_uuid = uuid.uuid4()

            self.stdout.write(f'  Grupo: {curso_base} | Hoja: {hoja} | Prof: {profesor} | Color: {color} | {len(asignaciones)} asignaciones')

            if not dry_run:
                with transaction.atomic():
                    for a in asignaciones:
                        a.grupo_asignacion = grupo_uuid
                        a.save(update_fields=['grupo_asignacion'])
                    total_actualizados += len(asignaciones)

        if dry_run:
            self.stdout.write(self.style.WARNING(f'\n[DRY RUN] Se actualizarian {total_actualizados} asignaciones en {len(grupos_multiples)} grupos'))
        else:
            self.stdout.write(self.style.SUCCESS(f'\nOK Completado: {total_actualizados} asignaciones actualizadas en {len(grupos_multiples)} grupos'))