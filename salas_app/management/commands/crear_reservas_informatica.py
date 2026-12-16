"""
Django management command para crear pares de reserva para cursos Informática/Industrial.
Detecta asignaturas en múltiples mallas (ICIT-23, ICIN-23, CRV, CIA) y crea su par reserva.
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from salas_app.models import Asignatura, MallaAsignaturaSemestre, Malla


class Command(BaseCommand):
    help = 'Crea asignaturas reserva para cursos Informática/Industrial en múltiples mallas'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Solo muestra qué se crearía sin guardar',
        )
        parser.add_argument(
            '--sufijo',
            type=str,
            default=' (Reserva)',
            help='Sufijo para el nombre de la reserva (default: " (Reserva)")',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        sufijo = options['sufijo']

        # Cursos objetivo: informática/industrial que están en 2+ mallas (ICIT, ICIN, CRV, CIA)
        keywords = [
            'INFORMATICA', 'INDUSTRIAL', 'SOFTWARE', 'REDES', 'SISTEMA',
            'ARQUITECTURA', 'ESTRUCTURA', 'DATOS', 'COMPUTADOR', 'ALGORITMO',
            'PROGRAMACION', 'INGENIERIA SOFTWARE', 'CIENCIA DATOS', 'MINERIA',
            'BASE DE DATOS', 'PROYECTO', 'INTELIGENCIA', 'MACHINE LEARNING',
            'REALIDAD', 'ELECTRONICA', 'MECATRONICA', 'TELECOMUNICACIONES',
            'EVALUACION', 'GERENCIA', 'ARQUITECTURA SISTEMAS'
        ]

        mallas_objetivo = {'ICIT-23', 'ICIN-23', 'CRV', 'CIA'}

        # Buscar asignaturas en múltiples mallas objetivo
        candidatos = []
        for a in Asignatura.objects.all().order_by('nombre'):
            nombre = a.nombre.upper()
            if not any(k in nombre for k in keywords):
                continue

            # Verificar en cuántas mallas objetivo está
            rels = MallaAsignaturaSemestre.objects.filter(
                asignatura=a,
                malla__codigo__in=mallas_objetivo
            ).select_related('malla')

            mallas_codigos = set(r.malla.codigo for r in rels)
            if len(mallas_codigos) >= 2:
                # Verificar si YA tiene reserva (excluir las que YA son reserva)
                nombre_upper = a.nombre.upper()
                es_ya_reserva = (
                    nombre_upper.endswith('(RESERVA)') or
                    nombre_upper.endswith(' RESERVA') or
                    nombre_upper.endswith('(R)')
                )

                tiene_reserva = Asignatura.objects.filter(
                    nombre__iexact=a.nombre + sufijo
                ).exists()

                if not tiene_reserva and not es_ya_reserva:
                    candidatos.append({
                        'asignatura': a,
                        'mallas': mallas_codigos,
                        'niveles': set(r.nivel for r in rels)
                    })

        self.stdout.write(f'Candidatos para crear reserva: {len(candidatos)}')

        creadas = 0
        for c in candidatos:
            a = c['asignatura']
            mallas = ', '.join(sorted(c['mallas']))
            niveles = ', '.join(str(n) for n in sorted(c['niveles']))

            # Generar código reserva: agregar R al final o similar
            codigo_base = a.codigo
            if len(codigo_base) <= 8:
                codigo_reserva = codigo_base + 'R'
            else:
                codigo_reserva = codigo_base[:-1] + 'R'

            # Asegurar código único
            orig = codigo_reserva
            contador = 1
            while Asignatura.objects.filter(codigo=codigo_reserva).exists():
                codigo_reserva = f"{orig[:7]}{contador}"
                contador += 1

            nombre_reserva = a.nombre + sufijo

            self.stdout.write(f'  Crear: {nombre_reserva}')
            self.stdout.write(f'    Original: {a.codigo} ({a.nombre}) | Mallas: {mallas} | Niveles: {niveles}')
            self.stdout.write(f'    Reserva:  {codigo_reserva} | {nombre_reserva}')

            if not dry_run:
                with transaction.atomic():
                    reserva = Asignatura.objects.create(
                        codigo=codigo_reserva,
                        nombre=nombre_reserva,
                        nivel=a.nivel,  # mismo nivel base
                        id_area=a.id_area
                    )
                    # Copiar relaciones MallaAsignaturaSemestre
                    for rel in MallaAsignaturaSemestre.objects.filter(asignatura=a):
                        if rel.malla.codigo in mallas_objetivo:
                            MallaAsignaturaSemestre.objects.get_or_create(
                                malla=rel.malla,
                                asignatura=reserva,
                                nivel=rel.nivel
                            )
                    creadas += 1

        if dry_run:
            self.stdout.write(self.style.WARNING(f'\n[DRY RUN] Se crearian {len(candidatos)} reservas'))
        else:
            self.stdout.write(self.style.SUCCESS(f'\nOK Completado: {creadas} reservas creadas'))