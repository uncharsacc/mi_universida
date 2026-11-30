import json

with open('semestres_finales.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

# Reglas especiales - SOBRESCRITURAS MANUALES para casos problemáticos
MANUAL_TIPOS = {
    # CBI
    'CBI25PR': 'normal',
    'CBI25PRI': 'practica_titulo',
    'CBI25PRP': 'practica_titulo',
    'CBI25TT1': 'practica_titulo',
    'CBI25TT2': 'practica_titulo',
    'CBI25TT': 'normal',
    'CBI25IPF': 'normal',
    'CBI25RPP': 'normal',
    'CBI25TID': 'normal',
    'CBI25BE': 'normal',
    'CBI25AIE': 'normal',
    'CBI25IB': 'normal',
    'CBI25IF': 'normal',
    'CBI25IFR': 'reserva',
    'CBI25EMR': 'reserva',
    # CRV
    'CRV24P1S': 'normal',
    'CRV24P2V': 'normal',
    'CRV24PT1': 'practica_titulo',
    'CRV24PT2': 'practica_titulo',
    'CRV24PPP': 'practica_titulo',
    'CRV24T3P': 'normal',
    'CRV24T1A': 'normal',
    'CRV24TE': 'normal',
    'CRV24RL': 'normal',
    'CRV24DV1': 'normal',
    'CRV24II': 'normal',
    'CRV24MA': 'normal',
    'CRV24MAR': 'reserva',
    'CRV24IPR': 'reserva',
    'CRV24DVR': 'reserva',
    'CRV24OCR': 'reserva',
    'CRV24MER': 'reserva',
    # CIA
    'CIA26P1S': 'normal',
    'CIA26P2V': 'normal',
    'CIA26PT1': 'practica_titulo',
    'CIA26PT2': 'practica_titulo',
    'CIA26PPP': 'practica_titulo',
    'CIA26PI': 'practica_titulo',
    'CIA26T3P': 'normal',
    'CIA26T1A': 'normal',
    'CIA26T2N': 'normal',
    'CIA26MAA': 'normal',
    'CIA26II': 'normal',
    'CIA26HM1': 'normal',
    'CIA26HMR': 'reserva',
    'CIA26MA': 'normal',
    'CIA26MAR': 'reserva',
    'CIA26IPR': 'reserva',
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
        # Semestre 1: Matemáticas, Química, Física, Programación básica, Intro Ingeniería
        'CBI25MA': 1, 'CBI25QG': 1, 'CBI25QGR': 1, 'CBI25IF': 1, 'CBI25IFR': 1,
        'CBI25PR': 1, 'CBI25IB': 1,
        # Semestre 2: Cálculo diferencial, Química orgánica, Mecánica, Biología celular
        'CBI25CD': 2, 'CBI25QO': 2, 'CBI25QOR': 2, 'CBI25ME': 2, 'CBI25MER': 2, 'CBI25BC': 2,
        # Semestre 3: Álgebra lineal, Cálculo integral
        'CBI25AL': 3, 'CBI25CI': 3,
        # Semestre 4: Ecuaciones diferenciales, Cálculo vectorial, Programación biomédica, Anatomía I
        'CBI25ED': 4, 'CBI25CV': 4, 'CBI25PB': 4, 'CBI25I1': 4,
    },
    'CRV': {
        # Semestre 1: Programación, Matemáticas
        'CRV24IP': 1, 'CRV24IPR': 1, 'CRV24MA': 1, 'CRV24MAR': 1,
        # Semestre 2: Cálculo diferencial, Álgebra, POO, Diseño, Taller II
        'CRV24CD': 2, 'CRV24ALG': 2, 'CRV24PO': 2, 'CRV24DI': 2, 'CRV24T2N': 2,
        # Semestre 3: Álgebra lineal
        'CRV24ALL': 3,
        # Semestre 4: Cálculo vectorial, Mecánica, PE2, DV2, Arquitectura
        'CRV24CV': 4, 'CRV24ME': 4, 'CRV24MER': 4, 'CRV24PE2': 4, 'CRV24DV2': 4, 'CRV24AS': 4,
        # Semestre 5: Ecuaciones diferenciales
        'CRV24EDI': 5,
        # Semestre 6: Electrónica, Práctica inicial
        'CRV24EL': 6, 'CRV24PI': 6,
    },
    'CIA': {
        # Semestre 1: Programación, Matemáticas
        'CIA26IP': 1, 'CIA26IPR': 1, 'CIA26MA': 1, 'CIA26MAR': 1,
        # Semestre 2: Cálculo diferencial, Diseño, Paradigmas
        'CIA26CD': 2, 'CIA26DI': 2, 'CIA26PP': 2,
        # Semestre 3: Álgebra lineal
        'CIA26AL': 3,
        # Semestre 4: Cálculo vectorial, Mecánica, Arquitectura
        'CIA26CV': 4, 'CIA26ME': 4, 'CIA26AS': 4,
        # Semestre 5: Ecuaciones diferenciales
        'CIA26EDI': 5,
        # Semestre 6: Computación evolutiva
        'CIA26CE': 6,
    }
}

def asignar_semestres_con_reglas(cursos, anclas):
    grafo = {}
    prereqs_map = {}
    codigos = set()
    curso_info = {}

    for c in cursos:
        codigo = c['codigo']
        codigos.add(codigo)
        curso_info[codigo] = c
        grafo[codigo] = []
        prereq_str = c['prereq']
        if prereq_str:
            prereqs = [p.strip() for p in prereq_str.split(',')]
            prereqs_map[codigo] = prereqs
            for p in prereqs:
                if p not in grafo:
                    grafo[p] = []
                grafo[p].append(codigo)
        else:
            prereqs_map[codigo] = []

    for c in cursos:
        prereq_str = c['prereq']
        if prereq_str:
            for p in [p.strip() for p in prereq_str.split(',')]:
                if p not in codigos:
                    codigos.add(p)
                    if p not in grafo:
                        grafo[p] = []
                    curso_info[p] = {'codigo': p, 'nombre': p, 'prereq': ''}

    from collections import deque
    in_degree = {n: 0 for n in grafo}
    for n in grafo:
        for succ in grafo[n]:
            in_degree[succ] += 1

    queue = deque([n for n in grafo if in_degree[n] == 0])
    nivel_base = {}
    processed = set()

    while queue:
        queue = deque(sorted(queue))
        n = queue.popleft()
        processed.add(n)

        min_nivel = 1
        for p in prereqs_map.get(n, []):
            if p in nivel_base:
                min_nivel = max(min_nivel, nivel_base[p] + 1)

        if n in anclas:
            if anclas[n] < min_nivel:
                print(f"  CONFLICTO ANCLA: {n} ancla={anclas[n]} prereqs>={min_nivel}")
            nivel_base[n] = anclas[n]
        else:
            if n in nivel_base:
                nivel_base[n] = max(nivel_base[n], min_nivel)
            else:
                nivel_base[n] = min_nivel

        for succ in grafo[n]:
            in_degree[succ] -= 1
            if in_degree[succ] == 0:
                queue.append(succ)

    if len(processed) != len(grafo):
        no_procesados = set(grafo.keys()) - processed
        for n in no_procesados:
            if n not in nivel_base:
                nivel_base[n] = 1

    # Reservas: mapear a base
    reserva_map = {}
    for c in cursos:
        if get_tipo_curso(c['codigo'], c['nombre']) == 'reserva':
            base_codigo = c['codigo'].replace('R', '').replace('RESERVA', '').strip()
            for c2 in cursos:
                if c2['codigo'] != c['codigo'] and c2['codigo'] in base_codigo:
                    reserva_map[c['codigo']] = c2['codigo']
                    break

    # Asignar con reglas
    nivel_final = {}
    por_asignar = []
    for c in cursos:
        codigo = c['codigo']
        if codigo in anclas:
            nivel_final[codigo] = anclas[codigo]
        else:
            por_asignar.append(c)

    por_asignar.sort(key=lambda x: (nivel_base.get(x['codigo'], 1), x['codigo']))

    sem_count = {}
    for sem in nivel_final.values():
        sem_count[sem] = sem_count.get(sem, 0) + 1

    for c in por_asignar:
        codigo = c['codigo']
        nombre = c['nombre']
        tipo = get_tipo_curso(codigo, nombre)
        base_nivel = nivel_base.get(codigo, 1)

        if tipo == 'reserva':
            base = reserva_map.get(codigo)
            if base and base in nivel_final:
                nivel_final[codigo] = nivel_final[base]
            else:
                nivel_final[codigo] = base_nivel

        elif tipo == 'practica_titulo':
            target_range = range(8, 11)
            best_sem = min(target_range, key=lambda s: sem_count.get(s, 0))
            nivel_final[codigo] = max(base_nivel, best_sem)

        elif tipo == 'electivo':
            target_range = range(6, 10)
            best_sem = min(target_range, key=lambda s: sem_count.get(s, 0))
            nivel_final[codigo] = max(base_nivel, best_sem)

        elif tipo == 'minor':
            target_range = range(7, 10)
            best_sem = min(target_range, key=lambda s: sem_count.get(s, 0))
            nivel_final[codigo] = max(base_nivel, best_sem)

        elif tipo == 'formacion_transversal':
            target_range = range(1, 7)
            ft_count = {}
            for cc, ss in nivel_final.items():
                if get_tipo_curso(cc, curso_info.get(cc, {}).get('nombre', '')) == 'formacion_transversal':
                    ft_count[ss] = ft_count.get(ss, 0) + 1
            best_sem = min(target_range, key=lambda s: ft_count.get(s, 0))
            nivel_final[codigo] = max(base_nivel, best_sem)

        else:
            candidates = [max(base_nivel, s) for s in range(base_nivel, 11)]
            best_sem = min(candidates, key=lambda s: sem_count.get(s, 0))
            nivel_final[codigo] = best_sem

        sem = nivel_final[codigo]
        sem_count[sem] = sem_count.get(sem, 0) + 1

    return nivel_final, prereqs_map

# Aplicar
for sheet_name in ['CBI', 'CRV', 'CIA']:
    print(f"\n{'='*60}")
    print(f"=== {sheet_name} - Asignación con reglas ===")
    print(f"{'='*60}")

    nivel, prereqs_map = asignar_semestres_con_reglas(data[sheet_name], anchors[sheet_name])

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

with open('semestres_finales_v2.json', 'w', encoding='utf-8') as f:
    out = {}
    for sheet_name in ['CBI', 'CRV', 'CIA']:
        out[sheet_name] = []
        for c in data[sheet_name]:
            out[sheet_name].append({
                'codigo': c['codigo'],
                'nombre': c['nombre'],
                'prereq': c['prereq'],
                'semestre_final': c['semestre_final'],
                'es_ancla': c['codigo'] in anchors[sheet_name]
            })
    json.dump(out, f, ensure_ascii=False, indent=2)

print("\n\nResultados v2 guardados")