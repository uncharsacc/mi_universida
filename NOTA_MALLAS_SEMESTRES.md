# NOTA: Mallas CBI, CRV, CIA - Semestres por corregir

## Estado actual (2025-11-27)
Se cargaron las 3 mallas desde `requisitos_3_carreras.xlsx`:
- **CBI** (Ing. Biomédica): 64 cursos, 9 niveles calculados
- **CRV** (Realidad Virtual): 67 cursos, 10 niveles calculados  
- **CIA** (IA/Interacción): 64 cursos, 9 niveles calculados

## Problema
El Excel **NO trae columna de semestre/nivel**. El script asignó niveles por **topological sort** (solo por prerequisitos internos).

**Resultado:** Nivel 1 tiene **18-27 cursos** (imposible para un semestre real).

### Cursos mal ubicados en Nivel 1 (ejemplos):
| Tipo | Cursos que cayeron en Nivel 1 pero NO son semestre 1 |
|------|-----------------------------------------------------|
| **Reservas** | QUÍMICA GENERAL (R), MECÁNICA (R), ELÉCTRICIDAD Y MAGNETISMO (R), etc. |
| **Electivas** | ELECTIVO I, II, III, ELECTIVO I/II/III |
| **Formación Transversal (FT)** | ANTROPOLOGÍA, ÉTICA, INGLÉS I/II, IDENTIDAD PERSONAL, PERSONA Y TRASCENDENCIA, TALLER PENSAMIENTO... |
| **Minor** | MINOR DESARROLLO PROFESIONAL |
| **Prácticas/Proyectos/Título** | PRÁCTICA INICIAL, PROYECTO DE TÍTULO I/II, PRÁCTICA PROFESIONAL... |
| **Cursos con prereq externo** | CCLI252 (requiere CCLI251) → debería ser Nivel 2+ |

## Qué se necesita
**El usuario va a proveer los semestres reales** (1-10) para cada curso de cada malla.

## Próximo paso
1. Usuario entrega: lista de códigos + semestre real por malla
2. Script de actualización: `UPDATE MallaAsignaturaSemestre SET nivel = X WHERE malla = 'CBI' AND asignatura_codigo = 'Y'`
3. Verificar prerrequisitos coherentes (que prereq esté en semestre anterior)

---
*Documentado para arreglar cuando el usuario pase la info.*