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

# Anclas desde PA (datos reales de semestre)
anchors = {
    'CBI': {
        'CBI25MA': 1, 'CBI25QG': 1, 'CBI25QGR': 1, 'CBI25IF': 1, 'CBI25IFR': 1,
        'CBI25PR': 1, 'CBI25IB': 1,
        'CBI25CD': 2, 'CBI25QO': 2, 'CBI25QOR': 2, 'CBI25ME': 2, 'CBI25MER': 2, 'CBI25BC': 2,
        'CBI25AL': 3, 'CBI25CI': 3,
        'CBI25ED': 4, 'CBI25CV': 4, 'CBI25PB': 4, 'CBI25I1': 4,
        'CBI25BD': 7,   # BD antes para desbloquear PS
        'CBI25PS': 8,   # PS antes para desbloquear IA/PI
        'CBI25IA': 9,   # IA antes para TVA/IAP
        'CBI25PI': 9,   # PI antes para TVA/IAP
        'CBI25IEC': 8,  # IEC antes para TVA/HDF
        'CBI25ES': 6,   # ES antes que BD/LP
        'CBI25EL': 6,   # EL antes que MI (sem 7)
        'CBI25MI': 7,   # MI antes que IEC
        'CBI25LP': 9,   # LP antes que EP
    },
    'CRV': {
        'CRV24IP': 1, 'CRV24IPR': 1, 'CRV24MA': 1, 'CRV24MAR': 1,
        'CRV24CD': 2, 'CRV24ALG': 2, 'CRV24PO': 2, 'CRV24DI': 2, 'CRV24T2N': 2,
        'CRV24ALL': 3,
        'CRV24CV': 4, 'CRV24ME': 4, 'CRV24MER': 4, 'CRV24PE2': 4, 'CRV24DV2': 4,
        'CRV24EDI': 5,
        'CRV24EDA': 4,  # EDA antes que AS (anchor)
        'CRV24EL': 6, 'CRV24PI': 6,
        'CRV24P1S': 5,  # P1S antes que PI (anchor)
        'CRV24AS': 5,  # AS antes que RCC
        'CRV24DR1': 6,  # DR1 antes para DR2
        'CRV24DR2': 7,  # DR2 antes para P2V/IS
        'CRV24HP': 7,   # HP antes para P2V/SC (moved from 8 to allow P2V sem 8)
        'CRV24RCC': 6,  # RCC antes que HP/BDN
        'CRV24PE1': 3,  # PE1 antes que PE2 (sem 4)
        'CRV24P2V': 8,  # P2V después de HP (sem 7)
        'CRV24IA1': 8,  # IA1 antes que IA2
        'CRV24MO2': 9,  # MO2 antes que SG (moved from 8)
        'CRV24PT1': 9,  # PT1 después de P2V (sem 8)
        'CRV24MO1': 7,  # MO1 antes que MO2/DEU
    },
    'CIA': {
        'CIA26IP': 1, 'CIA26IPR': 1, 'CIA26MA': 1, 'CIA26MAR': 1,
        'CIA26CD': 2, 'CIA26DI': 2, 'CIA26PP': 2,
        'CIA26ALG': 2,  # ALG antes que AL (anchor)
        'CIA26AL': 3,
        'CIA26CV': 4, 'CIA26ME': 4, 'CIA26AS': 4,
        'CIA26EDI': 5,
        'CIA26PE1': 4,  # PE1 antes que PE2 (moved from 5)
        'CIA26PE2': 5,  # PE2 antes que CE (moved from 6)
        'CIA26CE': 6,
        'CIA26CI': 3,   # CI antes que CV/EDI
        'CIA26P1S': 6,  # P1S antes para DR1/PI (moved from 7)
        'CIA26DR1': 7,  # DR1 antes para DR2 (moved from 8)
        'CIA26DR2': 9,  # DR2 antes para P2V/IS (moved from 8)
        'CIA26HP': 8,   # HP antes para P2V/SC (moved from 9)
        'CIA26LL1': 8,  # LL1 antes para P2V (moved from 9)
        'CIA26MCT': 8,  # MCT antes que RO/COV (moved from 9)
        'CIA26RO': 9,  # RO antes que COV
        'CIA26P2V': 9,  # P2V después de DR2 (sem 8)
        'CIA26HM2': 5,  # HM2 antes que P1S (moved from 6)
        'CIA26BDN': 7,  # BDN antes que LL1/IS (moved from 8)
        'CIA26RCC': 6,  # RCC antes que BDN (moved from 7)
        'CIA26AS': 5,   # AS antes que CE (sem 6)
        'CIA26DR2': 8,  # DR2 antes para P2V/IS (moved from 8)
    }
}
# Prerequisitos CORREGIDOS (basados en lógica curricular + anclas PA)
# Los prereqs originales del Excel tenían muchos errores (ciclos, orden inverso)
CORRECTED_PREREQS = {
    'CBI': {
        'CBI25CD': ['CBI25MA'],
        'CBI25QO': ['CBI25QG'],
        'CBI25QOR': [],
        'CBI25ME': ['CBI25IF'],
        'CBI25MER': [],
        'CBI25BC': [],
        'CBI25AL': ['CBI25MA'],
        'CBI25CI': ['CBI25CD'],
        'CBI25BQ': ['CBI25QO', 'CBI25BC'],
        'CBI25IG': ['CBI25BC', 'CBI25QO'],
        'CBI25ED': ['CBI25CI', 'CBI25AL'],
        'CBI25CV': ['CBI25CI'],
        'CBI25I1': ['CBI25BC', 'CBI25QO'],  # Anatomía requiere base bio/química
        'CBI25PB': ['CBI25PR'],
        'CBI25I2': ['CBI25I1'],
        'CBI25EM': ['CBI25ME', 'CBI25CD'],
        'CBI25RPP': ['CCLI252'],
        'CBI25I3': ['CBI25I2'],
        'CBI25IPF': ['CBI25RPP'],
        'CBI25CO': ['CBI25EM'],
        'CBI25EAD': ['CBI25EM', 'CBI25ED'],
        'CBI25BM': ['CBI25CO', 'CBI25I3'],
        'CBI25EL': ['CBI25EM'],
        'CBI25ES': ['CBI25AL', 'CBI25CV'],
        'CBI25MI': ['CBI25EL'],
        'CBI25IEC': ['CBI25MI', 'CBI25EL'],
        'CBI25BD': ['CBI25PB', 'CBI25ES'],
        'CBI25PS': ['CBI25BD'],
        'CBI25IA': ['CBI25PS'],
        'CBI25PI': ['CBI25PS', 'CBI25I3'],
        'CBI25LP': ['CBI25AIE', 'CBI25ES'],
        'CBI25EP': ['CBI25LP'],
        'CBI25BF': ['CBI25CO', 'CBI25I3'],
        'CBI25BMO': ['CBI25BM', 'CBI25BF'],
        'CBI25HDF': ['CBI25IEC'],
        'CBI25TVA': ['CBI25PI', 'CBI25IA', 'CBI25IEC'],
        'CBI25IAP': ['CBI25PI', 'CBI25IA'],
        'CBI25TT': ['CBI25IEC', 'CBI25IA'],
        # Sin prereqs (semestre 1 o electivos/prácticas)
        'CBI25MA': [], 'CBI25QG': [], 'CBI25QGR': [], 'CBI25IF': [], 'CBI25IFR': [],
        'CBI25PR': [], 'CBI25IB': [], 'CBI25EMR': [],
        'CCLI251': [], 'CCLI252': ['CCLI251'],
        'CCLS232': [], 'CCLS233': [], 'CCLS235': [], 'CCLS236': [], 'CCLS237': [],
        'CBI25AIE': [], 'CBI25BE': [], 'CBI25TID': [],
        'CBI25EL1': [], 'CBI25EL2': [], 'MINOR': [],
        'CBI25PRI': [], 'CBI25PRP': [], 'CBI25TT1': [], 'CBI25TT2': [], 'CBI25MF': ['CBI25CO'],
    },
    'CRV': {
        'CRV24CD': ['CRV24MA'],
        'CRV24ALG': ['CRV24MA'],
        'CRV24PO': ['CRV24IP'],
        'CRV24DI': [],  # Diseño I no requiere DV1 (DV1 viene después)
        'CRV24T2N': [],  # Taller II no requiere T1A
        'CRV24ALL': ['CRV24ALG'],
        'CRV24PE': ['CRV24ALG'],
        'CRV24PE1': ['CRV24PO'],
        'CRV24CV': ['CRV24CD', 'CRV24ALL'],
        'CRV24DV2': ['CRV24DI'],
        'CRV24ME': ['CRV24CD'],
        'CRV24PE2': ['CRV24PE1'],
        'CRV24EDI': ['CRV24CD', 'CRV24ALL'],
        'CRV24AS': ['CRV24EDA'],
        'CRV24RCC': ['CRV24AS'],
        'CRV24AP': ['CRV24PE'],
        'CRV24T3P': ['CRV24T2N'],
        'CRV24EDA': ['CRV24PO'],
        'CRV24HP': ['CRV24RCC'],
        'CRV24EL': ['CRV24ME'],
        'CRV24PI': ['CRV24P1S'],
        'CRV24IA1': ['CRV24EDA'],
        'CRV24MO1': ['CRV24DV2', 'CCLI252'],
        'CRV24P1S': ['CRV24PE2', 'CRV24DV2'],
        'CRV24DEU': ['CRV24MO1'],
        'CRV24DR1': ['CRV24P1S'],
        'CRV24IA2': ['CRV24IA1'],
        'CRV24DR2': ['CRV24DR1'],
        'CRV24MO2': ['CRV24MO1'],
        'CRV24CG': ['CRV24IA1'],
        'CRV24CI': ['CRV24CD'],
        'CRV24LLM': ['CRV24IA2'],
        'CRV24MCT': ['CRV24EL'],
        'CRV24OC': ['CRV24ME'],
        'CRV24P2V': ['CRV24DR2', 'CRV24HP'],
        'CRV24IS': ['CRV24DR2', 'CRV24BDN'],
        'CRV24SC': ['CRV24HP'],
        'CRV24BDN': ['CRV24RCC'],
        'CRV24PPP': ['CRV24P2V'],
        'CRV24PT1': ['CRV24P2V'],
        'CRV24PT2': ['CRV24PT1'],
        'CRV24RO': ['CRV24MCT'],
        'CRV24SG': ['CRV24MO2'],
        'CRV24IEC': ['CRV24PE', 'CRV24PI'],
        'CRV24CVI': ['CRV24IA1'],
        # Sin prereqs
        'CRV24MA': [], 'CRV24MAR': [], 'CRV24IP': [], 'CRV24IPR': [],
        'CRV24DVR': [], 'CRV24OCR': [], 'CRV24MER': [],
        'CCLI251': [], 'CCLI252': ['CCLI251'],
        'CCLS230': [], 'CCLS232': [], 'CCLS233': [], 'CCLS235': [], 'CCLS236': [],
        'CRV24T1A': [], 'CRV24RL': [], 'CRV24DV1': [], 'CRV24II': [], 'CRV24TE': [],
        'MINOR': [], 'ELECT_DIH': [], 'ELECT_REXT': [],
    },
    'CIA': {
        'CIA26CD': ['CIA26MA'],
        'CIA26DI': [],  # No requiere T1A
        'CIA26PP': ['CIA26IP'],
        'CIA26ALG': ['CIA26MA'],
        'CIA26AL': ['CIA26ALG'],
        'CIA26CI': ['CIA26CD'],
        'CIA26EDA': ['CIA26PP'],
        'CIA26T2N': ['CIA26IP'],
        'CIA26PE1': ['CIA26PP'],
        'CIA26AS': ['CIA26EDA'],
        'CIA26CV': ['CIA26CI'],
        'CIA26ME': ['CIA26CD'],
        'CIA26T3P': ['CIA26T2N'],
        'CIA26EDI': ['CIA26CI'],
        'CIA26EL': ['CIA26ME'],
        'CIA26IM1': ['CIA26EDA'],
        'CIA26RCC': ['CIA26AS'],
        'CIA26BDN': ['CIA26RCC'],
        'CIA26PE2': ['CIA26PE1'],
        'CIA26HM2': ['CIA26DI'],
        'CIA26P1S': ['CIA26PE2', 'CIA26HM2'],
        'CIA26CE': ['CIA26PE2', 'CIA26AS'],
        'CIA26IM2': ['CIA26IM1'],
        'CIA26DR1': ['CIA26P1S'],
        'CIA26MCT': ['CIA26EL'],
        'CIA26PE': ['CIA26ALG'],
        'CIA26AP': ['CIA26PE'],
        'CIA26RL': ['CIA26IM2'],
        'CIA26DL1': ['CIA26IM2'],
        'CIA26OC': ['CIA26ME'],
        'CIA26DR2': ['CIA26DR1'],
        'CIA26RO': ['CIA26MCT'],
        'CIA26LL1': ['CIA26BDN'],
        'CIA26IEC': ['CIA26PE'],
        'CIA26DL2': ['CIA26DL1'],
        'CIA26HP': ['CIA26BN'],  # CIA26BN no existe, asumir sin prereq
        'CIA24SC': ['CIA26HP'],
        'CIA26IS': ['CIA26BDN', 'CIA26DR2'],
        'CIA26P2V': ['CIA26DR2', 'CIA26HP', 'CIA26LL1'],
        'CIA26MAA': ['CIA26T3P', 'CIA26PE2'],
        'CIA26COV': ['CIA26RO'],
        'CIA26PI': ['CIA26P1S'],
        'CIA26PPP': ['CIA26P2V'],
        'CIA26PT1': ['CIA26P2V'],
        'CIA26PT2': ['CIA26P2V'],
        'CIA26RCC': ['CIA26AS'],
        'CIALL2': ['CIA26LL1'],
        # Sin prereqs
        'CIA26MA': [], 'CIA26MAR': [], 'CIA26IP': [], 'CIA26IPR': [],
        'CIA26HMR': [], 'CIA26T1A': [], 'CIA26HM1': [], 'CIA26II': [],
        'CCLI251': [], 'CCLI252': ['CCLI251'],
        'CCLS232': [], 'CCLS233': [], 'CCLS235': [], 'CCLS236': [], 'CCLS237': [],
        'MINOR': [], 'ELECT_REXT': [], 'ELECT_FUC': [],
    }
}

def build_graph(cursos, prereq_map):
    grafo = defaultdict(list)
    codigos = set()
    curso_info = {}
    final_prereqs = {}

    for c in cursos:
        codigo = c['codigo']
        codigos.add(codigo)
        curso_info[codigo] = c
        prereqs = prereq_map.get(codigo, [])
        final_prereqs[codigo] = prereqs
        for p in prereqs:
            grafo[p].append(codigo)

    for c in cursos:
        codigo = c['codigo']
        prereqs = prereq_map.get(codigo, [])
        for p in prereqs:
            if p not in codigos:
                codigos.add(p)
                grafo[p] = []
                curso_info[p] = {'codigo': p, 'nombre': p, 'prereq': ''}
                final_prereqs[p] = []

    return grafo, final_prereqs, codigos, curso_info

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

def solve(cursos, anclas, prereq_map):
    grafo, prereqs_map, codigos, curso_info = build_graph(cursos, prereq_map)
    nivel, prereqs_map = initial_assignment(cursos, anclas, grafo, prereqs_map, codigos, curso_info)
    nivel = fix_violations(nivel, prereqs_map, codigos, anclas)
    return nivel, prereqs_map

out = {}
for sheet_name in ['CBI', 'CRV', 'CIA']:
    print(f"\n{'='*60}")
    print(f"=== {sheet_name} ===")
    print(f"{'='*60}")

    prereq_map = CORRECTED_PREREQS[sheet_name]
    nivel, prereqs_map = solve(data[sheet_name], anchors[sheet_name], prereq_map)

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
            'prereq': ', '.join(prereqs_map.get(c['codigo'], [])),
            'semestre_final': c['semestre_final'],
            'es_ancla': c['es_ancla']
        })

with open('semestres_finales_final.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print("\n\nResultados FINALES guardados en semestres_finales_final.json")