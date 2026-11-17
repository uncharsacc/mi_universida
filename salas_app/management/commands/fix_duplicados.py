#!/usr/bin/env python3
"""
Fix DB: Merge duplicate Asignatura records between mallas.
Uses canonical codes from INF-2023 as master.

Usage: python manage.py fix_duplicados
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from salas_app.models import Asignatura, MallaAsignaturaSemestre, MallaRequisito, Malla


# Mapeo: codigo_iciv -> codigo_canonico (INF-2023)
CANONICOS = {
    'MATEMA': 'MAT', 'CALCUL': 'CALDIF', 'CALCUL1': 'CALINT', 'CALCUL2': 'CALVEC',
    'ALGEBR': 'ALG', 'ALGEBR1': 'ALGLIN', 'ECUACI': 'ECUDIF', 'CALOR': 'CALY',
    'EDP': 'ESTDES', 'INFERE': 'ESTDES', 'MODELO': 'MODELO', 'INVEST': 'INVEST',
    'MICROE': 'MICROE', 'MACROE': 'MACROE', 'CONTAB': 'CONTAB', 'EVALUA': 'EVADE',
    'FINANZ': 'FINANZ', 'GESTIO': 'GESTIO', 'GESTIO1': 'GESTIO1', 'GADS': 'GADS',
    'GIE': 'GIE', 'FLUIDO': 'FLUIDO', 'PROCES': 'PROCES', 'SIMULA': 'SIMULA',
    'MARKET': 'MARKET', 'GERENC': 'GERDE', 'TEORÍA': 'TEOORG', 'INNOVA': 'INNY',
    'TALLER': 'TALLER', 'ELECTR': 'ELECTR', 'TERMOD': 'TERMOD', 'INTROD': 'INTA1',
    'INTROD1': 'INTA', 'PROGRA': 'PRO', 'PROGRA1': 'PROAVA', 'BASED': 'BASDE',
    'QUIMIC': 'QUI', 'MECANI': 'MEC', 'IDENTI': 'IDEPER', 'TEE': 'TALDE1',
    'TEO': 'TALDE2', 'THC': 'TALDE', 'TALLER1': 'TALDE', 'TIL': 'TALDE3',
    'INGLES': 'ING1', 'INGLES1': 'ING2', 'INGLES2': 'ING3', 'INGLES3': 'ING4',
    'PRACTI': 'PRAINI', 'PRACTI1': 'PRAPRE', 'PROYEC': 'PRODE', 'PROYEC1': 'PRODE1',
    'PERSON': 'PERY', 'ALLA': 'APRDE', 'FLC': 'FILDE', 'ANTROP': 'ANTFIL',
    'ÉTICA': 'ETI', 'ESTRAT': 'ESTRAT', 'INTELI': 'INTDE', 'LOGÍST': 'LOGÍST',
    'ELECTI': 'ELECTI', 'E(S': 'E(S', 'E(I': 'E(I', 'E(N': 'E(N',
    'ELG': 'ELG', 'ELS': 'ELS',
}


class Command(BaseCommand):
    help = 'Merge duplicate Asignatura records between mallas using INF-2023 as canonical'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("=== FIX DB DUPLICATES ===\n"))

        # 1. Verificar códigos canónicos existen en INF-2023
        canon_existentes = set(Asignatura.objects.filter(
            mallaasignaturasemestre__malla__codigo='INF-2023'
        ).values_list('codigo', flat=True))

        faltantes = set(CANONICOS.values()) - canon_existentes
        if faltantes:
            self.stdout.write(self.style.WARNING(f"ADVERTENCIA: Códigos canónicos no existen en INF-2023: {faltantes}"))
        else:
            self.stdout.write(self.style.SUCCESS("OK: Todos los códigos canónicos existen en INF-2023"))

        # 2. Para cada código ICIV, reasignar relaciones al canónico
        with transaction.atomic():
            malla_iciv = Malla.objects.get(codigo='ICIV-2023')
            reasignados = 0
            eliminados = 0

            for codigo_iciv, codigo_canon in CANONICOS.items():
                try:
                    asig_iciv = Asignatura.objects.get(codigo=codigo_iciv)
                    asig_canon = Asignatura.objects.get(codigo=codigo_canon)
                except Asignatura.DoesNotExist:
                    self.stdout.write(f"  SKIP: {codigo_iciv} o {codigo_canon} no existe")
                    continue

                if asig_iciv.id_asignatura == asig_canon.id_asignatura:
                    continue

                self.stdout.write(f"  Merging: {asig_iciv.codigo} ({asig_iciv.nombre}) -> {asig_canon.codigo} ({asig_canon.nombre})")

                # Reasignar MallaAsignaturaSemestre
                rels = MallaAsignaturaSemestre.objects.filter(asignatura=asig_iciv)
                for rel in rels:
                    # Verificar si ya existe relación con el canónico en misma malla+nivel
                    existe = MallaAsignaturaSemestre.objects.filter(
                        malla=rel.malla, asignatura=asig_canon, nivel=rel.nivel
                    ).exists()
                    if existe:
                        self.stdout.write(f"    - Nivel {rel.nivel}: ya existe, borrando duplicado")
                        rel.delete()
                    else:
                        rel.asignatura = asig_canon
                        rel.save()
                        reasignados += 1
                        self.stdout.write(f"    - Nivel {rel.nivel}: reasignado")

                # Reasignar MallaRequisito (padre)
                reqs_padre = MallaRequisito.objects.filter(asignatura_padre=asig_iciv)
                for req in reqs_padre:
                    existe = MallaRequisito.objects.filter(
                        malla=req.malla, asignatura_hija=req.asignatura_hija, asignatura_padre=asig_canon
                    ).exists()
                    if existe:
                        req.delete()
                    else:
                        req.asignatura_padre = asig_canon
                        req.save()

                # Reasignar MallaRequisito (hija)
                reqs_hija = MallaRequisito.objects.filter(asignatura_hija=asig_iciv)
                for req in reqs_hija:
                    existe = MallaRequisito.objects.filter(
                        malla=req.malla, asignatura_hija=asig_canon, asignatura_padre=req.asignatura_padre
                    ).exists()
                    if existe:
                        req.delete()
                    else:
                        req.asignatura_hija = asig_canon
                        req.save()

                # Eliminar Asignatura ICIV huérfana
                asig_iciv.delete()
                eliminados += 1

            self.stdout.write(self.style.NOTICE("\n=== RESULTADO ==="))
            self.stdout.write(f"Relaciones reasignadas: {reasignados}")
            self.stdout.write(f"Asignaturas ICIV eliminadas: {eliminados}")

            # Verificar
            total_asigs = Asignatura.objects.count()
            self.stdout.write(f"Total Asignatura en BD: {total_asigs}")

            # Verificar mallas
            for m in Malla.objects.all():
                cnt = MallaAsignaturaSemestre.objects.filter(malla=m).count()
                self.stdout.write(f"  {m.codigo}: {cnt} asignaturas")