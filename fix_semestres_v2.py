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

def build_graph(cursos):
    grafo = defaultdict(list)
    prereqs_map = {}
    codigos = set()
    curso_info = {}

    for c in cursos:
        codigo = c['codigo']
        codigos.add(codigo)
        curso_info[codigo] = c
        prereq_str = c['prereq']
        if prereq_str:
            prereqs = [p.strip() for p in prereq_str.split(',')]
            prereqs_map[codigo] = prereqs
            for p in prereqs:
                grafo[p].append(codigo)
        else:
            prereqs_map[codigo] = []

    for c in cursos:
        prereq_str = c['prereq']
        if prereq_str:
            for p in [p.strip() for p in prereq_str.split(',')]:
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
    """Asignación inicial respetando anclas y tipos, con min_sem de prereqs."""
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

    # Anclas primero
    for codigo, sem in anclas.items():
        if codigo in codigos:
            nivel[codigo] = sem
            sem_count[sem] += 1
            t = get_tipo_curso(codigo, curso_info.get(codigo, {}).get('nombre', ''))
            tipo_count[sem][t] += 1

    # Luego el resto en orden topológico
    for codigo in topo:
        if codigo in nivel or codigo not in codigos:
            continue
        min_s = min_sem.get(codigo, 1)
        tipo = get_tipo_curso(codigo, curso_info.get(codigo, {}).get('nombre', ''))

        if tipo == 'reserva':
            base = None
            for c in cursos:
                if c['codigo'] != codigo:
                    base_name = c['codigo'].replace('R', '').replace('RESERVA', '').strip()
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
    """Itera corrigiendo violaciones: si A requiere B y sem(A) <= sem(B), mueve A a sem(B)+1."""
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

        # Mover cursos que violan
        moved = set()
        for codigo, prereq, sem_c, sem_p in violations:
            if codigo in anclas:
                # No mover anclas - mover prereq si no es ancla
                if prereq not in anclas:
                    new_sem = min(sem_c - 1, 9)  # prereq al menos 1 antes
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

        # Rebalancear: si algún semestre tiene >8, mover cursos no-ancla hacia arriba
        sem_count = defaultdict(int)
        for c, s in nivel.items():
            sem_count[s] += 1

        for sem in range(1, 11):
            while sem_count[sem] > 8:
                # Encontrar curso no-ancla en este sem para mover arriba
                candidates = [c for c, s in nivel.items() if s == sem and c not in anclas]
                if not candidates:
                    break
                # Mover el que menos dependientes tenga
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

def solve(cursos, anclas):
    grafo, prereqs_map, codigos, curso_info = build_graph(cursos)
    nivel, prereqs_map = initial_assignment(cursos, anclas, grafo, prereqs_map, codigos, curso_info)
    nivel = fix_violations(nivel, prereqs_map, codigos, anclas)
    return nivel, prereqs_map

out = {}
for sheet_name in ['CBI', 'CRV', 'CIA']:
    print(f"\n{'='*60}")
    print(f"=== {sheet_name} ===")
    print(f"{'='*60}")

    nivel, prereqs_map = solve(data[sheet_name], anchors[sheet_name])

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

with open('semestres_finales_v4.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print("\n\nResultados v4 guardados")