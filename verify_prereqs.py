import json

with open('semestres_finales_v5.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print("=== VERIFICACIÓN DE PREREQUISITOS ===\n")

total_violations = 0
for sheet_name in ['CBI', 'CRV', 'CIA']:
    print(f"\n{'='*60}")
    print(f"=== {sheet_name} ===")
    print(f"{'='*60}")

    curso_sem = {}
    for c in data[sheet_name]:
        curso_sem[c['codigo']] = c['semestre_final']

    violations = []
    for c in data[sheet_name]:
        codigo = c['codigo']
        sem = c['semestre_final']
        prereq_str = c['prereq']
        if prereq_str:
            prereqs = [p.strip() for p in prereq_str.split(',')]
            for p in prereqs:
                if p in curso_sem:
                    p_sem = curso_sem[p]
                    if p_sem >= sem:
                        violations.append((codigo, c['nombre'], sem, p, curso_sem.get(p, '?'), p_sem))

    if violations:
        print(f"\n  VIOLACIONES ({len(violations)}):")
        for v in violations:
            print(f"    {v[0]} (sem {v[2]}) '{v[1]}' requiere {v[3]} (sem {v[5]})")
        total_violations += len(violations)
    else:
        print("  Sin violaciones ✓")

print(f"\n{'='*60}")
print(f"TOTAL VIOLACIONES: {total_violations}")
print(f"{'='*60}")