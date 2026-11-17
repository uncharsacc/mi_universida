# PLAN DE IMPLEMENTACIÓN - MEJORAS ARQUITECTÓNICAS

## Objetivo
Implementar todas las mejoras del documento ARQUITECTURA_MEJORAS.md + eliminar rol "administrativo" (solo 3 roles: administrador, secretario_academico, profesor).

---

## FASE 1: MODELOS Y ROLES (Base de datos)
- [ ] 1.1 Actualizar `models.py`: Simplificar validaciones de rol, mantener solo 3 roles
- [ ] 1.2 Crear migración para cambios de roles si es necesario

## FASE 2: UNIFICAR ASISTENTE (Prioridad ALTA)
- [ ] 2.1 Eliminar `asistente_rapido` + `confirmar_asistente` (2 vistas + session)
- [ ] 2.2 Crear `asistente_unificado` (1 POST atómico que use disponibilidad real del profe en TODO el año)
- [ ] 2.3 Actualizar `urls.py`: Eliminar rutas viejas, añadir nueva
- [ ] 2.4 Actualizar `menu_principal.html`: Modal unificado, JS simplificado
- [ ] 2.5 Eliminar `ver_horario_profe` (duplicado de home con filtro)

## FASE 3: TEMPLATES - EXTRACCIÓN DE PARTIALS (Prioridad ALTA)
- [ ] 3.1 `menu_principal.html` → Extraer `_modal_asistente.html`, `_modal_admin.html`
- [ ] 3.2 `index.html` → Extraer `_header_horario.html`, `_tabla_horario.html`, `_modal_reserva.html`, `_modal_admin_reserva.html`, `_modal_detalle.html`, `_modales_anio_semestre.html`
- [ ] 3.3 `generador_rapido.html` → Separar JS a `static/js/generador_rapido.js` (ES module), partials `_asignatura_card.html`, `_match_panel.html`
- [ ] 3.4 `cargador_malla.html` → Mover JS a `static/js/cargador_malla.js`
- [ ] 3.5 `boton.html` → Simplificar lógica de roles (3 roles)

## FASE 4: DJANGO FORMS (Prioridad ALTA)
- [ ] 4.1 Crear `forms.py` con:
    - `ReservaForm` (crear_reserva)
    - `ReservaAdminForm` (crear_reserva_administrativa)
    - `DisponibilidadForm` (guardar_disponibilidad)
    - `EditarReservaForm` (editar_reserva)
    - `AsistenteForm` (asistente_unificado)
    - `AnioAcademicoForm` + `SemestreForm` (unificados)
- [ ] 4.2 Actualizar vistas para usar Forms + clean()

## FASE 5: URLS NAMED + REVERSE() (Prioridad ALTA)
- [ ] 5.1 Eliminar URLs hardcodeadas en templates (`/horario/`, `/horario/profesor/...`)
- [ ] 5.2 Usar `{% url 'name' %}` y `reverse()` en todas partes

## FASE 6: MANAGEMENT COMMANDS (Prioridad MEDIA)
- [ ] 6.1 Crear `management/commands/cargar_malla.py`
- [ ] 6.2 Crear `management/commands/fix_duplicados.py` (de `fix_db_duplicates.py`)
- [ ] 6.3 Crear `management/commands/parse_xlsx.py` (de `parse_malla_diagrama.py` + `xlsx_diagrama_a_csv.py`)
- [ ] 6.4 Eliminar scripts sueltos en raíz

## FASE 7: SERVICES LAYER (Prioridad ALTA - Ya empezado)
- [ ] 7.1 Verificar `services/generador_horarios.py` está completo
- [ ] 7.2 Mover lógica de negocio restante de views.py a services/

## FASE 8: TESTS (Prioridad ALTA)
- [ ] 8.1 Configurar pytest
- [ ] 8.2 Tests para `generador_horarios.py` (match distribuye, rollback, hoja auto-crea por nivel)
- [ ] 8.3 Tests para forms y vistas críticas

## FASE 9: STATIC JS MODULES (Prioridad MEDIA)
- [ ] 9.1 `static/js/generador_rapido.js` como ES module
- [ ] 9.2 `static/js/cargador_malla.js` como ES module
- [ ] 9.3 `static/js/horario.js` para index.html

## FASE 10: LIMPIEZA FINAL
- [ ] 10.1 Eliminar archivos no usados: `malla_revisar.py`, `editor_malla.html`, `test_canonico.csv`, `test_output.csv`, `malla_iciv_2023_auto.json`, `base_de_datos_abril/`, `salas_abril_respaldo/`
- [ ] 10.2 Verificar que todo funciona
- [ ] 10.3 Actualizar ARQUITECTURA_MEJORAS.md con estado final