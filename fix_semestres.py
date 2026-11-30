import json
from collections import defaultdict, deque

with open('semestres_finales.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

# Reglas especiales - SOBRESCRITURAS MANUALES para casos problemáticos
MANUAL_TIPOS = {
    # CBI
    'CBI25PR': 'normal', 'CBI25PRI': 'practica_titulo', 'CBI25PRP': 'practica_titulo',
    'CBI25TT1': 'practica_titulo', 'CBI25TT2': 'practica_titulo', 'CBI25TT': 'normal',
    'CBI25IPF': 'normal', 'CBI25RPP': 'normal', 'CBI25TID': 'normal',
    'CBI25BE': 'normal', 'CBI25AIE': 'normal', 'CBI25IB': 'normal',
    'CBI25IF': 'normal', 'CBI25IFR': 'reserva', 'CBI25EMR': 'reserva',
    # CRV
    'CRV24P1S': 'normal', 'CRV24P2V': 'normal', 'CRV24PT1': 'practica_titulo',
    'CRV24PT2': 'practica_titulo', 'CRV24PPP': 'practica_titulo',
    'CRV24T3P': 'normal', 'CRV24T1A': 'normal', 'CRV24TE': 'normal',
    'CRV24RL': 'normal', 'CRV24DV1': 'normal', 'CRV24II': 'normal',
    'CRV24MA': 'normal', 'CRV24MAR': 'reserva', 'CRV24IPR': 'reserva',
    'CRV24DVR': 'reserva', 'CRV24OCR': 'reserva', 'CRV24MER': 'reserva',
    # CIA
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

# Anclas desde PA (deben respetarse)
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

def solve_semesters(cursos, anclas):
    """Resuelve semestres satisfaciendo prerequisitos y anclas, balanceando carga."""

    # Construir grafo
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

    # Añadir prereqs que no están en cursos
    for c in cursos:
        prereq_str = c['prereq']
        if prereq_str:
            for p in [p.strip() for p in prereq_str.split(',')]:
                if p not in codigos:
                    codigos.add(p)
                    if p not in grafo:
                        grafo[p] = []
                    curso_info[p] = {'codigo': p, 'nombre': p, 'prereq': ''}
                    prereqs_map[p] = []

    # Topological sort para orden de procesamiento
    in_degree = defaultdict(int)
    for n in grafo:
        for succ in grafo[n]:
            in_degree[succ] += 1

    queue = deque([n for n in codigos if in_degree[n] == 0])
    topo_order = []
    while queue:
        queue = deque(sorted(queue))
        n = queue.popleft()
        topo_order.append(n)
        for succ in grafo[n]:
            in_degree[succ] -= 1
            if in_degree[succ] == 0:
                queue.append(succ)

    # Calcular mínimo semestre por prerequisitos (longest path)
    min_sem = {}
    for n in topo_order:
        ms = 1
        for p in prereqs_map.get(n, []):
            if p in min_sem:
                ms = max(ms, min_sem[p] + 1)
        if n in anclas:
            # Ancla fija - si viola prereq, reportar
            if anclas[n] < ms:
                print(f"  ⚠️ CONFLICTO ANCLA: {n} ancla={anclas[n]} pero min_prereq={ms}")
            min_sem[n] = anclas[n]
        else:
            min_sem[n] = ms

    # Ahora asignar semestres finales balanceando carga
    sem_count = defaultdict(int)
    sem_courses = defaultdict(list)
    tipo_count = defaultdict(lambda: defaultdict(int))  # sem -> tipo -> count
    nivel_final = {}

    # Primero asignar anclas
    for codigo, sem in anclas.items():
        if codigo in codigos:
            nivel_final[codigo] = sem
            sem_count[sem] += 1
            sem_courses[sem].append(codigo)
            t = get_tipo_curso(codigo, curso_info.get(codigo, {}).get('nombre', ''))
            tipo_count[sem][t] += 1

    # Procesar en orden topológico (respetando prereqs)
    for codigo in topo_order:
        if codigo in nivel_final:
            continue
        if codigo not in codigos:
            continue

        min_s = min_sem.get(codigo, 1)
        tipo = get_tipo_curso(codigo, curso_info.get(codigo, {}).get('nombre', ''))

        # Determinar rango objetivo según tipo
        if tipo == 'reserva':
            # Buscar curso base
            base_codigo = None
            for c in cursos:
                if c['codigo'] != codigo:
                    base_name = c['codigo'].replace('R', '').replace('RESERVA', '').strip()
                    if codigo.replace('R', '').replace('RESERVA', '').strip() in c['codigo']:
                        base_codigo = c['codigo']
                        break
            if base_codigo and base_codigo in nivel_final:
                target_sem = nivel_final[base_codigo]
            else:
                target_sem = min_s
        elif tipo == 'practica_titulo':
            target_range = range(8, 11)
            target_sem = max(min_s, min(target_range, key=lambda s: sem_count[s]))
        elif tipo == 'electivo':
            target_range = range(6, 10)
            target_sem = max(min_s, min(target_range, key=lambda s: sem_count[s]))
        elif tipo == 'minor':
            target_range = range(7, 10)
            target_sem = max(min_s, min(target_range, key=lambda s: sem_count[s]))
        elif tipo == 'formacion_transversal':
            target_range = range(1, 7)
            ft_count = {s: tipo_count[s].get('formacion_transversal', 0) for s in target_range}
            target_sem = max(min_s, min(target_range, key=lambda s: ft_count[s]))
        else:
            target_sem = min_s
            # Buscar semestre con menos carga >= min_s
            candidates = [s for s in range(min_s, 11) if sem_count[s] < 8]  # max 8 por sem
            if candidates:
                target_sem = min(candidates, key=lambda s: sem_count[s])
            else:
                target_sem = min_s

        # Asegurar que no exceda semestre 10
        target_sem = min(max(target_sem, min_s), 10)

        nivel_final[codigo] = target_sem
        sem_count[target_sem] += 1
        sem_courses[target_sem].append(codigo)
        tipo_count[target_sem][tipo] += 1

    return nivel_final, prereqs_map, min_sem

# Aplicar
out = {}
for sheet_name in ['CBI', 'CRV', 'CIA']:
    print(f"\n{'='*60}")
    print(f"=== {sheet_name} ===")
    print(f"{'='*60}")

    nivel, prereqs_map, min_sem = solve_semesters(data[sheet_name], anchors[sheet_name])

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
                ms = min_sem.get(c, 1)
                print(f"    {c} | {nombre} | Tipo: {tipo} | min_prereq: {ms} | prereqs: {prereq}{ancla}")

    for c in data[sheet_name]:
        c['semestre_final'] = nivel.get(c['codigo'], 1)
        c['min_prereq'] = min_sem.get(c['codigo'], 1)
        c['es_ancla'] = c['codigo'] in anchors[sheet_name]

    out[sheet_name] = []
    for c in data[sheet_name]:
        out[sheet_name].append({
            'codigo': c['codigo'],
            'nombre': c['nombre'],
            'prereq': c['prereq'],
            'semestre_final': c['semestre_final'],
            'min_prereq': c['min_prereq'],
            'es_ancla': c['es_ancla']
        })

with open('semestres_finales_v3.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print("\n\nResultados v3 guardados")