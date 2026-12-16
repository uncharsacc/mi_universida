"""
Django management command para corregir grupos fusionados incorrectamente por el backfill.
Cada sección = 2 Teoría + 1 Lab = 3 bloques. Grupos con más de 3 bloques se dividen.
"""
import uuid
from django.core.management.base import BaseCommand
from django.db import transaction
from salas_app.models import AsignacionesClases


class Command(BaseCommand):
    help = 'Divide grupos fusionados (más de 3 bloques) en secciones correctas de 2T+1L'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Solo muestra qué se haría sin guardar cambios',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']

        # Buscar grupos con más de 3 asignaciones (deberían ser 3 por sección: 2T+1L)
        from django.db.models import Count
        grupos_grandes = AsignacionesClases.objects.filter(
            grupo_asignacion__isnull=False
        ).values('grupo_asignacion').annotate(
            c=Count('id_asignacion')
        ).filter(c__gt=3)

        self.stdout.write(f'Grupos con más de 3 bloques: {grupos_grandes.count()}')

        total_corregidos = 0
        for g in grupos_grandes:
            grupo_id = g['grupo_asignacion']
            count = g['c']

            items = list(AsignacionesClases.objects.filter(
                grupo_asignacion=grupo_id
            ).order_by('dia_semana', 'id_bloque_id'))

            self.stdout.write(f'\nGrupo {grupo_id}: {count} asignaciones')

            # Agrupar por día - cada día con 2T+1L es una sección
            secciones_por_dia = {}
            for a in items:
                dia = a.dia_semana
                if dia not in secciones_por_dia:
                    secciones_por_dia[dia] = {'teoria': [], 'lab': []}
                if '(Teor' in a.nombre_curso:
                    secciones_por_dia[dia]['teoria'].append(a)
                elif '(Lab' in a.nombre_curso:
                    secciones_por_dia[dia]['lab'].append(a)

            # Verificar cuántas secciones válidas hay (2T+1L por día)
            secciones_validas = []
            for dia, bloques in secciones_por_dia.items():
                if len(bloques['teoria']) == 2 and len(bloques['lab']) >= 1:
                    secciones_validas.append((dia, bloques))
                    self.stdout.write(f'  Sección día {dia}: {len(bloques["teoria"])}T + {len(bloques["lab"])}L')

            if len(secciones_validas) <= 1:
                self.stdout.write(f'  -> Ya es una sola sección o no se puede dividir')
                continue

            # Asignar nuevo UUID a cada sección (excepto la primera que mantiene el original)
            for idx, (dia, bloques) in enumerate(secciones_validas):
                if idx == 0:
                    # Primera sección mantiene el UUID original
                    nuevo_uuid = grupo_id
                    self.stdout.write(f'  Sección {idx+1} (día {dia}): mantiene UUID original')
                else:
                    nuevo_uuid = uuid.uuid4()
                    self.stdout.write(f'  Sección {idx+1} (día {dia}): NUEVO UUID {nuevo_uuid}')

                    if not dry_run:
                        with transaction.atomic():
                            for a in bloques['teoria'] + bloques['lab']:
                                a.grupo_asignacion = nuevo_uuid
                                a.save(update_fields=['grupo_asignacion'])
                            total_corregidos += len(bloques['teoria']) + len(bloques['lab'])

        if dry_run:
            self.stdout.write(self.style.WARNING(f'\n[DRY RUN] Se corregirian {total_corregidos} asignaciones'))
        else:
            self.stdout.write(self.style.SUCCESS(f'\nOK Completado: {total_corregidos} asignaciones movidas a nuevos grupos'))