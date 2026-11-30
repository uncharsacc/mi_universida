import json
from collections import defaultdict, deque

with open('semestres_finales.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

MANUAL_TIPOS = {
    'CBI25PR': 'normal', 'CBI25PRI': 'practica_titulo', 'CBI25PRP': 'practica_titulo',
    'CBI25TT1': 'practica_titulo', 'CBI25TT2': 'practica_titulo', 'CBI25TT': 'normal',
    'CBI25IPF': 'normal', 'CBI25RPP': 'normal', 'CBI25TID': 'normal',
    'CBI25BE': 'normal', 'CBI25AIE': 'normal', 'CBI25IB': 'normal',
    'CBI25IF': 'normal', 'CBI25IFR': 'reserva', 'CBI25EMR': 'reserva',
    'CRV24P1S': 'normal', 'CRV24P2V': 'normal', 'CRV24PT1': 'practica_titulo',
    'CRV24PT2': 'practica_titulo', 'CRV24PPP': 'practica_titulo',
    'CRV24T3P': 'normal', 'CRV24T1A': 'normal', 'CRV24TE': 'normal',
    'CRV24RL': 'normal', 'CRV24DV1': 'normal', 'CRV24II': 'normal',
    'CRV24MA': 'normal', 'CRV24MAR': 'reserva', 'CRV24IPR': 'reserva',
    'CRV24DVR': 'reserva', 'CRV24OCR': 'reserva', 'CRV24MER': 'reserva',
    'CIA26P1S': 'normal', 'CIA26P2V': 'normal', 'CIA26PT1': 'practica_titulo',
    'CIA26PT2': 'practica_titulo', 'CIA26PPP': 'practica_titulo',
    'CIA26PI': 'practica_titulo', 'CIA26T3P': 'normal', 'CIA26T1A': 'normal',
    'CIA26T2N': 'normal', 'CIA26MAA': 'normal', 'CIA26II': 'normal',
    'CIA26HM1': 'normal', 'CIA26HMR': 'reserva', 'CIA26MA': 'normal',
    'CIA26MAR': 'reserva', 'CIA26IPR': 'reserva',
}

def get_tipo_curso(codigo, nombre):
    if codigo in MANUAL_TIPOS:
        return MANUAL_TIPOS[codigo]
    nombre_upper = nombre.upper()
    codigo_upper = codigo.upper()
    if any(kw in nombre_upper for kw in ['PRACTICA PROFESIONAL', 'PRACTICA PRE-PROFESIONAL',
                                           'PROYECTO DE TITULO', 'PRACTICA INICIAL']):
        return 'practica_titulo'
    if 'ELECTIVO' in nombre_upper or 'ELECT_' in codigo_upper:
        return 'electivo'
    if '(FT)' in nombre_upper or 'FT' in nombre_upper or codigo.startswith('CCLS') or codigo.startswith('CCLI'):
        return 'formacion_transversal'
    if 'MINOR' in nombre_upper or codigo == 'MINOR':
        return 'minor'
    if '(R)' in nombre_upper or 'RESERVA' in nombre_upper or codigo_upper.endswith('R'):
        return 'reserva'
    return 'normal'

# Anclas desde PA (deben respetarse - son datos reales)
anchors = {
    'CBI': {
        'CBI25MA': 1, 'CBI25QG': 1, 'CBI25QGR': 1, 'CBI25IF': 1, 'CBI25IFR': 1,
        'CBI25PR': 1, 'CBI25IB': 1,
        'CBI25CD': 2, 'CBI25QO': 2, 'CBI25QOR': 2, 'CBI25ME': 2, 'CBI25MER': 2, 'CBI25BC': 2,
        'CBI25AL': 3, 'CBI25CI': 3,
        'CBI25ED': 4, 'CBI25CV': 4, 'CBI25PB': 4, 'CBI25I1': 4,
    },
    'CRV': {
        'CRV24IP': 1, 'CRV24IPR': 1, 'CRV24MA': 1, 'CRV24MAR': 1,
        'CRV24CD': 2, 'CRV24ALG': 2, 'CRV24PO': 2, 'CRV24DI': 2, 'CRV24T2N': 2,
        'CRV24ALL': 3,
        'CRV24CV': 4, 'CRV24ME': 4, 'CRV24MER': 4, 'CRV24PE2': 4, 'CRV24DV2': 4, 'CRV24AS': 4,
        'CRV24EDI': 5,
        'CRV24EL': 6, 'CRV24PI': 6,
    },
    'CIA': {
        'CIA26IP': 1, 'CIA26IPR': 1, 'CIA26MA': 1, 'CIA26MAR': 1,
        'CIA26CD': 2, 'CIA26DI': 2, 'CIA26PP': 2,
        'CIA26AL': 3,
        'CIA26CV': 4, 'CIA26ME': 4, 'CIA26AS': 4,
        'CIA26EDI': 5,
        'CIA26CE': 6,
    }
}

# Prerequisitos que son OBVIAMENTE erróneos (el prereq debería ser ANTES, no después)
# Detectados porque el ancla del curso está ANTES que el ancla del prereq
MANUAL_PREREQ_FIXES = {
    'CBI': {
        # CBI25I1 (Ancla sem 4) requiere CBI25BQ -> pero BQ es bioquímica, base para anatomía
        # El prereq real debería ser que BQ va ANTES de I1, no al revés
        'CBI25I1': ['CBI25BC', 'CBI25QO'],  # Biología celular + Química orgánica, NO Bioquímica
        'CBI25IG': ['CBI25BC', 'CBI25QO'],  # Genética requiere base bio/química
        'CBI25BQ': ['CBI25QO', 'CBI25BC'],  # Bioquímica requiere QO + BC (ya está bien)
        # CBI25EAD requiere CBI25EM (mismo sem en anclas) - EM ancla no existe, EM calculado
        'CBI25EAD': ['CBI25EM', 'CBI25ED'],  # EM antes que EAD
        'CBI25LP': ['CBI25AIE', 'CBI25ES'],  # ES antes que LP
        'CBI25IPF': ['CBI25RPP'],  # RPP antes que IPF
        'CBI25I3': ['CBI25I2'],  # I2 antes que I3
        'CBI25IEC': ['CBI25MI', 'CBI25EL'],  # MI y EL antes que IEC
        'CBI25PS': ['CBI25BD'],  # BD antes que PS (pero BD está en 10...) -> BD debería ser antes
        'CBI25EP': ['CBI25LP'],  # LP antes que EP
        'CBI25HDF': ['CBI25IEC'],  # IEC antes que HDF
        'CBI25IA': ['CBI25PS'],  # PS antes que IA
        'CBI25BMO': ['CBI25BM', 'CBI25BF'],  # BM y BF antes que BMO
        'CBI25TVA': ['CBI25PI', 'CBI25IA', 'CBI25IEC'],  # PI, IA, IEC antes que TVA
        'CBI25IAP': ['CBI25PI', 'CBI25IA'],  # PI, IA antes que IAP
    },
    'CRV': {
        # CRV24DI (ancla sem 2) requiere CRV24DV1 -> DV1 debería ser ANTES de DI
        'CRV24DI': [],  # DI no tiene prereq real, DV1 viene después
        'CRV24T2N': [],  # T2N no requiere T1A (T1A está en sem 10)
        'CRV24CV': ['CRV24CD', 'CRV24ALL'],  # CD y ALL antes que CV (CI está en 10, error)
        'CRV24PE2': ['CRV24PE1'],  # PE1 antes que PE2
        'CRV24EDI': ['CRV24CD', 'CRV24ALL'],  # CD y ALL antes que EDI
        'CRV24DEU': ['CRV24MO1'],  # MO1 antes que DEU
        'CRV24DR2': ['CRV24DR1'],  # DR1 antes que DR2
        'CRV24LLM': ['CRV24IA2'],  # IA2 antes que LLM
        'CRV24MO2': ['CRV24MO1'],  # MO1 antes que MO2
        'CRV24RO': ['CRV24MCT'],  # MCT antes que RO
        'CRV24P2V': ['CRV24DR2', 'CRV24HP'],  # DR2 y HP antes que P2V
        'CRV24IS': ['CRV24DR2', 'CRV24BDN'],  # DR2 y BDN antes que IS
        'CRV24SC': ['CRV24HP'],  # HP antes que SC
        'CRV24PPP': ['CRV24P2V'],  # P2V antes que PPP
        'CRV24PT2': ['CRV24PT1'],  # PT1 antes que PT2
    },
    'CIA': {
        'CIA26DI': [],  # DI no requiere T1A (T1A está en sem 9)
        'CIA26AL': ['CIA26ALG'],  # ALG antes que AL
        'CIA26T3P': ['CIA26T2N'],  # T2N antes que T3P
        'CIA26CV': ['CIA26CI'],  # CI antes que CV
        'CIA26PE2': ['CIA26PE1'],  # PE1 antes que PE2
        'CIA26AS': ['CIA26EDA'],  # EDA antes que AS
        'CIA26EDI': ['CIA26CI'],  # CI antes que EDI
        'CIA26PE': ['CIA26ALG'],  # ALG antes que PE
        'CIA26MAA': ['CIA26T3P', 'CIA26PE2'],  # T3P y PE2 antes que MAA
        'CIA26IM1': ['CIA26EDA'],  # EDA antes que IM1
        'CIA26P1S': ['CIA26PE2', 'CIA26HM2'],  # PE2 y HM2 antes que P1S
        'CIA26AP': ['CIA26PE'],  # PE antes que AP
        'CIA26DR1': ['CIA26P1S'],  # P1S antes que DR1
        'CIA26CE': ['CIA26PE2', 'CIA26AS'],  # PE2 y AS antes que CE
        'CIA26MCT': ['CIA26EL'],  # EL antes que MCT
        'CIA26RL': ['CIA26IM2'],  # IM2 antes que RL
        'CIA26DL1': ['CIA26IM2'],  # IM2 antes que DL1
        'CIA26LL1': ['CIA26BDN'],  # BDN antes que LL1
        'CIA26IEC': ['CIA26PE'],  # PE antes que IEC
        'CIA26DL2': ['CIA26DL1'],  # DL1 antes que DL2
        'CIA24SC': ['CIA26HP'],  # HP antes que SC
        'CIA26IS': ['CIA26BDN', 'CIA26DR2'],  # BDN y DR2 antes que IS
        'CIA26P2V': ['CIA26DR2', 'CIA26HP', 'CIA26LL1'],  # DR2, HP, LL1 antes que P2V
        'CIA26PPP': ['CIA26P2V'],  # P2V antes que PPP
        'CIA26PT1': ['CIA26P2V'],  # P2V antes que PT1
        'CIA26PT2': ['CIA26P2V'],  # P2V antes que PT2
    }
}

def build_graph(cursos, prereq_overrides=None):
    grafo = defaultdict(list)
    prereqs_map = {}
    codigos = set()
    curso_info = {}

    for c in cursos:
        codigo = c['codigo']
        codigos.add(codigo)
        curso_info[codigo] = c

        # Usar override si existe
        if prereq_overrides and codigo in prereq_overrides:
            prereqs = prereq_overrides[codigo]
        else:
            prereq_str = c['prereq']
            if prereq_str:
                prereqs = [p.strip() for p in prereq_str.split(',')]
            else:
                prereqs = []

        prereqs_map[codigo] = prereqs
        for p in prereqs:
            grafo[p].append(codigo)

    for c in cursos:
        if prereq_overrides and c['codigo'] in prereq_overrides:
            prereqs = prereq_overrides[c['codigo']]
        else:
            prereq_str = c['prereq']
            if prereq_str:
                prereqs = [p.strip() for p in prereq_str.split(',')]
            else:
                prereqs = []

        for p in prereqs:
            if p not in codigos:
                codigos.add(p)
                grafo[p] = []
                curso_info[p] = {'codigo': p, 'nombre': p, 'prereq': ''}
                prereqs_map[p] = []

    return grafo, prereqs_map, codigos, curso_info

def topological_order(grafo, codigos):
    in_degree = defaultdict(int)
    for n in grafo:
        for succ in grafo[n]:
            in_degree[succ] += 1

    queue = deque([n for n in codigos if in_degree[n] == 0])
    topo = []
    while queue:
        queue = deque(sorted(queue))
        n = queue.popleft()
        topo.append(n)
        for succ in grafo[n]:
            in_degree[succ] -= 1
            if in_degree[succ] == 0:
                queue.append(succ)
    return topo

def initial_assignment(cursos, anclas, grafo, prereqs_map, codigos, curso_info):
    topo = topological_order(grafo, codigos)

    min_sem = {}
    for n in topo:
        ms = 1
        for p in prereqs_map.get(n, []):
            if p in min_sem:
                ms = max(ms, min_sem[p] + 1)
        if n in anclas:
            min_sem[n] = anclas[n]
        else:
            min_sem[n] = ms

    sem_count = defaultdict(int)
    tipo_count = defaultdict(lambda: defaultdict(int))
    nivel = {}

    for codigo, sem in anclas.items():
        if codigo in codigos:
            nivel[codigo] = sem
            sem_count[sem] += 1
            t = get_tipo_curso(codigo, curso_info.get(codigo, {}).get('nombre', ''))
            tipo_count[sem][t] += 1

    for codigo in topo:
        if codigo in nivel or codigo not in codigos:
            continue
        min_s = min_sem.get(codigo, 1)
        tipo = get_tipo_curso(codigo, curso_info.get(codigo, {}).get('nombre', ''))

        if tipo == 'reserva':
            base = None
            for c in cursos:
                if c['codigo'] != codigo:
                    if codigo.replace('R', '').replace('RESERVA', '').strip() in c['codigo']:
                        base = c['codigo']
                        break
            if base and base in nivel:
                target = nivel[base]
            else:
                target = min_s
        elif tipo == 'practica_titulo':
            target = max(min_s, min(range(8, 11), key=lambda s: sem_count[s]))
        elif tipo == 'electivo':
            target = max(min_s, min(range(6, 10), key=lambda s: sem_count[s]))
        elif tipo == 'minor':
            target = max(min_s, min(range(7, 10), key=lambda s: sem_count[s]))
        elif tipo == 'formacion_transversal':
            ft_counts = {s: tipo_count[s].get('formacion_transversal', 0) for s in range(1, 7)}
            target = max(min_s, min(range(1, 7), key=lambda s: ft_counts[s]))
        else:
            candidates = [s for s in range(min_s, 11) if sem_count[s] < 8]
            target = min(candidates, key=lambda s: sem_count[s]) if candidates else min_s

        target = min(max(target, min_s), 10)
        nivel[codigo] = target
        sem_count[target] += 1
        tipo_count[target][tipo] += 1

    return nivel, prereqs_map

def fix_violations(nivel, prereqs_map, codigos, anclas, max_iter=50):
    for iteration in range(max_iter):
        violations = []
        for codigo in codigos:
            if codigo not in nivel:
                continue
            sem = nivel[codigo]
            for p in prereqs_map.get(codigo, []):
                if p in nivel and nivel[p] >= sem:
                    violations.append((codigo, p, sem, nivel[p]))

        if not violations:
            print(f"  Convergió en {iteration} iteraciones")
            break

        moved = set()
        for codigo, prereq, sem_c, sem_p in violations:
            if codigo in anclas:
                if prereq not in anclas:
                    new_sem = min(sem_c - 1, 9)
                    if new_sem > nivel[prereq]:
                        nivel[prereq] = new_sem
                        moved.add(prereq)
                continue

            new_sem = min(sem_p + 1, 10)
            if new_sem > sem_c:
                nivel[codigo] = new_sem
                moved.add(codigo)

        if not moved:
            print(f"  No se pudo resolver más en iteración {iteration}")
            break

        sem_count = defaultdict(int)
        for c, s in nivel.items():
            sem_count[s] += 1

        for sem in range(1, 11):
            while sem_count[sem] > 8:
                candidates = [c for c, s in nivel.items() if s == sem and c not in anclas]
                if not candidates:
                    break
                c = candidates[0]
                new_s = sem + 1
                while new_s <= 10 and sem_count[new_s] >= 8:
                    new_s += 1
                if new_s <= 10:
                    nivel[c] = new_s
                    sem_count[sem] -= 1
                    sem_count[new_s] += 1
                else:
                    break

    return nivel

def solve(cursos, anclas, prereq_overrides=None):
    grafo, prereqs_map, codigos, curso_info = build_graph(cursos, prereq_overrides)
    nivel, prereqs_map = initial_assignment(cursos, anclas, grafo, prereqs_map, codigos, curso_info)
    nivel = fix_violations(nivel, prereqs_map, codigos, anclas)
    return nivel, prereqs_map

out = {}
for sheet_name in ['CBI', 'CRV', 'CIA']:
    print(f"\n{'='*60}")
    print(f"=== {sheet_name} ===")
    print(f"{'='*60}")

    prereq_fix = MANUAL_PREREQ_FIXES.get(sheet_name, {})
    nivel, prereqs_map = solve(data[sheet_name], anchors[sheet_name], prereq_fix)

    max_sem = max(nivel.values()) if nivel else 0
    for sem in range(1, max_sem + 1):
        cursos_sem = [c for c, s in nivel.items() if s == sem and c in [x['codigo'] for x in data[sheet_name]]]
        if cursos_sem:
            print(f"\n  Semestre {sem} ({len(cursos_sem)} cursos):")
            for c in sorted(cursos_sem):
                nombre = next((x['nombre'] for x in data[sheet_name] if x['codigo'] == c), '')
                prereq = prereqs_map.get(c, [])
                ancla = " (ANCLA)" if c in anchors[sheet_name] else ""
                tipo = get_tipo_curso(c, nombre)
                print(f"    {c} | {nombre} | Tipo: {tipo} | prereqs: {prereq}{ancla}")

    for c in data[sheet_name]:
        c['semestre_final'] = nivel.get(c['codigo'], 1)
        c['es_ancla'] = c['codigo'] in anchors[sheet_name]

    out[sheet_name] = []
    for c in data[sheet_name]:
        out[sheet_name].append({
            'codigo': c['codigo'],
            'nombre': c['nombre'],
            'prereq': c['prereq'],
            'semestre_final': c['semestre_final'],
            'es_ancla': c['es_ancla']
        })

with open('semestres_finales_v5.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print("\n\nResultados v5 guardados")