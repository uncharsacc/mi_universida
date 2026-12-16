"""
Django management command para crear TODAS las reservas faltantes:
1. 5 faltantes Física/Química (TERMODINAMICA, CALOR Y ONDAS, MECANICA, QUIMICA, INTRODUCCION A LA ELECTRICIDAD)
   - Si no existe el curso base, créalo primero
   - Luego crea su reserva
2. 35 cursos Informática/Industrial sin reserva
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from salas_app.models import Asignatura, MallaAsignaturaSemestre, Malla, AreaAsignatura
import uuid


class Command(BaseCommand):
    help = 'Crea todas las reservas faltantes: 5 fisica/quimica + 35 informatica/industrial'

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

        mallas_objetivo = {'ICIT-23', 'ICIN-23', 'CRV', 'CIA', 'CBI'}

        # Obtener área por defecto (primera disponible)
        area_default = AreaAsignatura.objects.first()
        if not area_default:
            self.stdout.write(self.style.ERROR('No hay areas en la BD'))
            return

        self.stdout.write(f'Usando area por defecto: {area_default.nombre_area} (ID: {area_default.id_area})')

        # ============================================================
        # PARTE 1: 5 FALTANTES FISICA/QUIMICA
        # ============================================================
        # Definición de los 5 cursos: (nombre, codigo_sugerido, nivel, mallas_con_nivel)
        fisica_quimica = [
            {
                'nombre': 'TERMODINAMICA',
                'codigo': 'TERMO',
                'nivel': 3,
                'mallas': {'ICIT-23': 3, 'ICIN-23': 3},  # mismo patrón que CALOR Y ONDAS
            },
            {
                'nombre': 'CALOR Y ONDAS',
                'codigo': 'CALY',  # ya existe
                'nivel': 3,
                'mallas': {'ICIT-23': 3, 'ICIN-23': 3},
            },
            {
                'nombre': 'MECANICA',
                'codigo': 'MEC',  # ya existe
                'nivel': 2,
                'mallas': {'ICIT-23': 2, 'CBI': 2},
            },
            {
                'nombre': 'QUIMICA',
                'codigo': 'QUI',  # ya existe
                'nivel': 1,
                'mallas': {'ICIT-23': 1, 'ICIN-23': 1},
            },
            {
                'nombre': 'INTRODUCCION A LA ELECTRICIDAD',
                'codigo': 'INTELEC',
                'nivel': 2,
                'mallas': {'ICIT-23': 2, 'ICIN-23': 2},  # nivel 2 típico para intro electricidad
            },
        ]

        self.stdout.write('\n' + '='*60)
        self.stdout.write('PARTE 1: 5 FALTANTES FISICA/QUIMICA')
        self.stdout.write('='*60)

        creadas_fq_base = 0
        creadas_fq_reserva = 0

        for fc in fisica_quimica:
            nombre = fc['nombre']
            codigo_base = fc['codigo']
            nivel = fc['nivel']
            mallas_niveles = fc['mallas']

            # Buscar si existe el curso base
            base = Asignatura.objects.filter(nombre__iexact=nombre).first()

            if not base:
                # Crear curso base
                # Generar código único
                codigo = codigo_base
                orig = codigo
                contador = 1
                while Asignatura.objects.filter(codigo=codigo).exists():
                    codigo = f"{orig[:7]}{contador}"
                    contador += 1

                self.stdout.write(f'  Crear BASE: {nombre} | Código: {codigo} | Nivel: {nivel}')
                if not dry_run:
                    with transaction.atomic():
                        base = Asignatura.objects.create(
                            codigo=codigo,
                            nombre=nombre,
                            nivel=nivel,
                            id_area=area_default
                        )
                        # Crear relaciones MallaAsignaturaSemestre
                        for malla_cod, malla_nivel in mallas_niveles.items():
                            try:
                                malla = Malla.objects.get(codigo=malla_cod)
                                MallaAsignaturaSemestre.objects.get_or_create(
                                    malla=malla,
                                    asignatura=base,
                                    nivel=malla_nivel
                                )
                            except Malla.DoesNotExist:
                                self.stdout.write(self.style.WARNING(f'    Malla {malla_cod} no existe'))
                else:
                    # En dry-run, simular objeto base para crear reserva
                    base = type('obj', (object,), {'nombre': nombre, 'nivel': nivel, 'id_area': area_default, 'codigo': codigo})()
                creadas_fq_base += 1
            else:
                self.stdout.write(f'  BASE EXISTE: {base.codigo} | {base.nombre} | Nivel: {base.nivel}')

            # Ahora crear/verificar reserva para este curso base
            nombre_reserva = base.nombre + sufijo
            tiene_reserva = Asignatura.objects.filter(nombre__iexact=nombre_reserva).exists()

            if not tiene_reserva:
                # Generar código reserva
                codigo_reserva = base.codigo + 'R'
                if len(codigo_reserva) > 10:
                    codigo_reserva = codigo_reserva[:9] + 'R'

                orig = codigo_reserva
                contador = 1
                while Asignatura.objects.filter(codigo=codigo_reserva).exists():
                    codigo_reserva = f"{orig[:7]}{contador}"
                    contador += 1

                self.stdout.write(f'    -> Crear RESERVA: {nombre_reserva} | Código: {codigo_reserva}')
                if not dry_run:
                    with transaction.atomic():
                        reserva = Asignatura.objects.create(
                            codigo=codigo_reserva,
                            nombre=nombre_reserva,
                            nivel=base.nivel,
                            id_area=base.id_area
                        )
                        # Copiar relaciones de malla
                        for rel in MallaAsignaturaSemestre.objects.filter(asignatura=base):
                            if rel.malla.codigo in mallas_objetivo:
                                MallaAsignaturaSemestre.objects.get_or_create(
                                    malla=rel.malla,
                                    asignatura=reserva,
                                    nivel=rel.nivel
                                )
                creadas_fq_reserva += 1
            else:
                self.stdout.write(f'    -> RESERVA YA EXISTE: {nombre_reserva}')

        # ============================================================
        # PARTE 2: 35 INFORMATICA/INDUSTRIAL SIN RESERVA
        # ============================================================
        keywords = [
            'INFORMATICA', 'INDUSTRIAL', 'SOFTWARE', 'REDES', 'SISTEMA', 'ARQUITECTURA',
            'ESTRUCTURA', 'DATOS', 'COMPUTADOR', 'ALGORITMO', 'PROGRAMACION',
            'INGENIERIA SOFTWARE', 'CIENCIA DATOS', 'MINERIA', 'BASE DE DATOS',
            'PROYECTO', 'INTELIGENCIA', 'MACHINE LEARNING', 'REALIDAD', 'ELECTRONICA',
            'MECATRONICA', 'TELECOMUNICACIONES', 'EVALUACION', 'GERENCIA', 'ARQUITECTURA SISTEMAS',
            'CONTABILIDAD', 'EXTENDIDA', 'VIRTUALIZACION', 'TITULO', 'INTERACTIVO',
            'DIGITALES', 'NUBE', 'ECONOMICA', 'APRENDIZAJE'
        ]

        self.stdout.write('\n' + '='*60)
        self.stdout.write('PARTE 2: 35 INFORMATICA/INDUSTRIAL SIN RESERVA')
        self.stdout.write('='*60)

        candidatos = []
        for a in Asignatura.objects.all().order_by('nombre'):
            nombre = a.nombre.upper()
            if not any(k in nombre for k in keywords):
                continue

            # Verificar si YA tiene reserva (excluir las que YA son reserva)
            es_ya_reserva = (
                nombre.endswith('(RESERVA)') or
                nombre.endswith(' RESERVA') or
                nombre.endswith('(R)') or
                nombre.endswith(' (RESERVA)')
            )
            if es_ya_reserva:
                continue

            # Verificar si tiene par reserva
            tiene_reserva = Asignatura.objects.filter(
                nombre__iexact=a.nombre + sufijo
            ).exists()
            if tiene_reserva:
                continue

            # Verificar en mallas objetivo
            rels = MallaAsignaturaSemestre.objects.filter(
                asignatura=a,
                malla__codigo__in=mallas_objetivo
            ).select_related('malla')

            mallas_codigos = set(r.malla.codigo for r in rels)
            if mallas_codigos:
                candidatos.append({
                    'asignatura': a,
                    'mallas': mallas_codigos,
                    'niveles': set(r.nivel for r in rels)
                })

        self.stdout.write(f'Candidatos para crear reserva: {len(candidatos)}')

        creadas_inf = 0
        for c in candidatos:
            a = c['asignatura']
            mallas = ', '.join(sorted(c['mallas']))
            niveles = ', '.join(str(n) for n in sorted(c['niveles']))

            # Generar código reserva
            codigo_base = a.codigo
            if len(codigo_base) <= 8:
                codigo_reserva = codigo_base + 'R'
            else:
                codigo_reserva = codigo_base[:-1] + 'R'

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
                        nivel=a.nivel,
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
                    creadas_inf += 1

        # Resumen
        self.stdout.write('\n' + '='*60)
        self.stdout.write('RESUMEN')
        self.stdout.write('='*60)
        if dry_run:
            self.stdout.write(self.style.WARNING(
                f'[DRY RUN] Fisica/Quimica: {creadas_fq_base} bases + {creadas_fq_reserva} reservas | '
                f'Informatica/Industrial: {len(candidatos)} reservas'
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                f'OK Fisica/Quimica: {creadas_fq_base} bases + {creadas_fq_reserva} reservas creadas'
            ))
            self.stdout.write(self.style.SUCCESS(
                f'OK Informatica/Industrial: {creadas_inf} reservas creadas'
            ))