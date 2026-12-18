from django.shortcuts import render, redirect, get_object_or_404
from .models import Usuarios, BloquesHorarios, Salas, AsignacionesClases, Sedes, Edificios, AnioAcademico, HojaSemestre, DisponibilidadDocente, Malla, MallaAsignaturaSemestre, Asignatura, MallaRequisito, AreaAsignatura
from django.db import IntegrityError
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
import json
from django.db.models import Q
import random
from datetime import datetime
from .forms import ReservaForm, ReservaAdminForm, EditarReservaForm, DisponibilidadForm, AsistenteForm, AnioSemestreForm
from django.db.models import Max

def cargador_malla(request):
    """Vista para el cargador de mallas (HTML servido desde Django = sin CORS)"""
    return render(request, 'salas_app/cargador_malla.html')


def cambiar_anio_activo(request, anio_id):
    anio = get_object_or_404(AnioAcademico, id=anio_id)

    # Desactivar todos
    AnioAcademico.objects.update(activo=False)

    # Activar el seleccionado
    anio.activo = True
    anio.save()

    return redirect('/horario/')

def fijar_anio(request):
    anio_id = request.GET.get("anio_id")
    if anio_id:
        # 1. Quitamos el PIN a cualquier otro año para que solo haya uno activo
        AnioAcademico.objects.update(activo=False)
        
        # 2. Le ponemos el PIN al que elegiste
        anio = get_object_or_404(AnioAcademico, id=anio_id)
        anio.activo = True
        anio.save()
        
        # 3. Guardamos en sesión solo como backup, pero el home ya mirará la BD
        request.session["anio_fijo"] = anio_id
        
        messages.success(request, f"¡Periodo {anio.anio} fijado para todos! ✅")
    
    return redirect(request.META.get('HTTP_REFERER', 'home'))


def ver_asignaciones(request):
    anio_actual = AnioAcademico.objects.filter(activo=True).first()

    asignaciones = AsignacionesClases.objects.filter(anio=anio_actual)

    return render(request, "asignaciones.html", {
        "asignaciones": asignaciones,
        "anio_actual": anio_actual
    })

# --- LOGIN ---
def login_view(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        clave = request.POST.get('password', '').strip()
        
        user = Usuarios.objects.filter(
            correo_electronico__iexact=email, 
            contrasena=clave
        ).first()
        
        if user:
            request.session['usuario_id'] = user.id_usuario
            request.session['usuario_nombre'] = user.nombre_completo
            request.session['usuario_email'] = user.correo_electronico
            request.session['usuario_rol'] = user.rol
            return redirect('menu_principal') 
        else:
            return render(request, 'salas_app/login.html', {
                'error': 'Correo o contraseña incorrectos.'
            })
            
    return render(request, 'salas_app/login.html')

# --- HOME (VISTA PRINCIPAL) ---
def home(request):
    if 'usuario_id' not in request.session:
        return redirect('login')

    # 1. Recuperamos datos de la sesión
    rol = str(request.session.get('usuario_rol', '')).lower()
    nombre_usuario = request.session.get('usuario_nombre')
    usuario_id = request.session.get('usuario_id')

    # --- 1. LÓGICA DE JERARQUÍA FIJA ---
    lista_anios = AnioAcademico.objects.all().order_by('-anio')

    # 1. Si no existen años, crearlos automáticamente
    if not AnioAcademico.objects.exists():
        anio_actual = datetime.now().year
        anio1 = AnioAcademico.objects.create(anio=f"{anio_actual}-1", activo=True)
        anio2 = AnioAcademico.objects.create(anio=f"{anio_actual}-2", activo=False)

        HojaSemestre.objects.create(anio=anio1, nombre="1° Semestre")
        HojaSemestre.objects.create(anio=anio1, nombre="2° Semestre")
        HojaSemestre.objects.create(anio=anio2, nombre="1° Semestre")
        HojaSemestre.objects.create(anio=anio2, nombre="2° Semestre")
        lista_anios = AnioAcademico.objects.all().order_by('-anio')

    # --- AQUÍ ESTÁ LA CORRECCIÓN CLAVE ---
    # Buscamos el año marcado con el PIN (activo=True) en la BASE DE DATOS
    anio_con_pin = AnioAcademico.objects.filter(activo=True).first()
    if not anio_con_pin:
        anio_con_pin = lista_anios.first()

    # --- DECISIÓN DE QUÉ VER ---
    # Admin puede ver horario de un profesor específico vía ?profesor_id=
    # Secretario TAMBIÉN puede ver horarios de profesores (Gestión de Profesores)
    profesor_id_url = request.GET.get("profesor_id")
    profesor_nombre_filtro = None
    es_vista_admin_profe = False

    # Verificar si estamos en modo "solo ver sala"
    filtro_sala_url = request.GET.get("sala_id")
    es_vista_solo_sala = bool(filtro_sala_url)

    # Filtro de malla (solo admin) - viene de GET tras eliminar/editar/mover
    malla_id_url = request.GET.get("malla_id")
    if malla_id_url and malla_id_url.isdigit():
        malla_id_url = int(malla_id_url)
    else:
        malla_id_url = None

    if rol == 'administrador':
        # El admin puede navegar temporalmente con la URL ?anio_id=
        anio_id_url = request.GET.get("anio_id")
        if anio_id_url:
            anio_obj = AnioAcademico.objects.filter(id=anio_id_url).first()
        else:
            anio_obj = anio_con_pin

        # Si hay profesor_id en la URL, filtrar por ese profesor
        if profesor_id_url:
            profe_obj = Usuarios.objects.filter(id_usuario=profesor_id_url).first()
            if profe_obj:
                profesor_nombre_filtro = profe_obj.nombre_completo
                es_vista_admin_profe = True
    elif rol == 'secretario_academico':
        # Secretario: ve el año con PIN fijo, PUEDE ver horarios de profesores via ?profesor_id=
        anio_obj = anio_con_pin

        # Si hay profesor_id en la URL, filtrar por ese profesor (Gestión de Profesores)
        if profesor_id_url:
            profe_obj = Usuarios.objects.filter(id_usuario=profesor_id_url).first()
            if profe_obj:
                profesor_nombre_filtro = profe_obj.nombre_completo
                es_vista_admin_profe = True
    else:
        # PROFESORES: No eligen, ven el que tú dejaste con el PIN en la BD
        anio_obj = anio_con_pin

    # Fallback de seguridad
    if not anio_obj:
        anio_obj = anio_con_pin

    # Buscamos los semestres del año que quedó seleccionado
    lista_semestres = HojaSemestre.objects.filter(anio=anio_obj).order_by('nombre')

    # Solo admin puede cambiar hoja via URL; secretario y profesor usan la primera
    if rol == 'administrador' and not es_vista_solo_sala:
        hoja_id = request.GET.get('hoja_id')
        if hoja_id:
            hoja_actual = HojaSemestre.objects.filter(id=hoja_id).first()
        else:
            hoja_actual = lista_semestres.first()
    else:
        # Secretario y profesor siempre ven la primera hoja del año activo
        hoja_actual = lista_semestres.first()

    # --- 2. FILTRADO DE CLASES (RAMOS) ---
    bloques = BloquesHorarios.objects.all().order_by('hora_inicio')
    salas = Salas.objects.all().select_related('id_edificio')
    casas = Sedes.objects.all()

    # Obtener sala filtrada si hay filtro "solo ver sala"
    sala_filtrada = None
    if filtro_sala_url:
        sala_filtrada = Salas.objects.filter(id_sala=filtro_sala_url).first()

    # Construir queryset base según rol y vista
    if rol == 'administrador' or (rol == 'secretario_academico' and es_vista_admin_profe):
        # Admin y Secretario (viendo profesor específico): ven TODAS las reservas de esa hoja
        if hoja_actual:
            if es_vista_admin_profe and profesor_nombre_filtro:
                reservas = AsignacionesClases.objects.filter(
                    hoja=hoja_actual,
                    nombre_profesor=profesor_nombre_filtro
                ).select_related('id_sala')
            else:
                reservas = AsignacionesClases.objects.filter(hoja=hoja_actual).select_related('id_sala')
        else:
            reservas = []
    elif rol == 'secretario_academico':
        # Secretario en vista normal: ve sus propias reservas
        if hoja_actual:
            reservas = AsignacionesClases.objects.filter(nombre_profesor=nombre_usuario, hoja=hoja_actual).select_related('id_sala')
        else:
            reservas = []
    else:
        # Profesores: ven sus propios ramos de ESE año
        if hoja_actual:
            reservas = AsignacionesClases.objects.filter(nombre_profesor=nombre_usuario, hoja__anio=anio_obj).select_related('id_sala')
        else:
            reservas = []

    # Aplicar filtro "solo ver sala" si está activo
    # En modo "solo sala": Admin y Secretario ven TODAS las clases de esa sala
    # Profesor solo ve SUS clases en esa sala
    if sala_filtrada and reservas:
        if rol == 'profesor':
            reservas = reservas.filter(id_sala=sala_filtrada)
        else:
            # Admin y Secretario: obtener TODAS las reservas de esa sala en esa hoja
            reservas = AsignacionesClases.objects.filter(hoja=hoja_actual, id_sala=sala_filtrada).select_related('id_sala')

    # --- 3. CARGAR DISPONIBILIDAD ---
    mis_disponibilidades = []
    # Si admin/secretario ve horario de un profesor, mostrar disponibilidad de ESE profesor
    # Si no, mostrar del usuario logueado
    target_usuario_id = usuario_id
    if es_vista_admin_profe and profesor_id_url:
        target_usuario_id = profesor_id_url

    if target_usuario_id:
        from .models import DisponibilidadDocente
        dispo_queryset = DisponibilidadDocente.objects.filter(
            id_usuario_id=target_usuario_id,
            id_anio=anio_obj
        )
        mis_disponibilidades = [f"{d.id_bloque_id},{d.dia_semana}" for d in dispo_queryset]

    # --- 4. COLORES Y DICCIONARIOS ---
    import re
    malla_cache = {}

    # Paleta de colores con buen contraste para texto blanco
    # Cada color tiene: bg (fondo), text (color de texto), border (borde)
    COURSE_COLORS = [
        {'bg': '#1B3A5C', 'text': '#FFFFFF', 'border': '#152D46'},  # brand
        {'bg': '#2D6A3A', 'text': '#FFFFFF', 'border': '#245830'},  # success
        {'bg': '#8B2E2E', 'text': '#FFFFFF', 'border': '#752828'},  # danger
        {'bg': '#B8731E', 'text': '#FFFFFF', 'border': '#9D5F18'},  # warning
        {'bg': '#1B5A7A', 'text': '#FFFFFF', 'border': '#154860'},  # info
        {'bg': '#4C1D95', 'text': '#FFFFFF', 'border': '#3D1778'},  # purple
        {'bg': '#7C2D12', 'text': '#FFFFFF', 'border': '#6B240F'},  # amber dark
        {'bg': '#164E63', 'text': '#FFFFFF', 'border': '#113D4F'},  # teal dark
        {'bg': '#831843', 'text': '#FFFFFF', 'border': '#6D1337'},  # pink dark
        {'bg': '#365314', 'text': '#FFFFFF', 'border': '#2D4210'},  # lime dark
    ]

    for idx, res in enumerate(reservas):
        if not res.color_hex or res.color_hex == "#0d6efd":
            # Usar paleta cíclica en lugar de hash aleatorio
            color = COURSE_COLORS[idx % len(COURSE_COLORS)]
            res.color_hex = color['bg']
            res.color_text = color['text']
            res.color_border = color['border']
        else:
            # Si ya tiene color, calcular texto contrastante
            res.color_text = '#FFFFFF'
            res.color_border = res.color_hex

        # Extraer malla del nombre_curso: formato "MAT C1 (ICIV-2023) (Teoría)"
        match = re.search(r'\(([A-Z0-9-]+)\)\s*(?:NRC\d+\s*)?\((?:Teor|Lab)', res.nombre_curso)
        if match:
            malla_codigo = match.group(1)
            # Cachear lookup de malla_id por código
            if malla_codigo not in malla_cache:
                try:
                    malla_obj = Malla.objects.filter(codigo=malla_codigo).first()
                    malla_cache[malla_codigo] = malla_obj.id_malla if malla_obj else None
                except:
                    malla_cache[malla_codigo] = None
            res.malla_id = malla_cache[malla_codigo]
        else:
            res.malla_id = None

    edificios_dict = {}
    for c in casas:
        edif_list = list(Edificios.objects.filter(id_sede=c.id_sede).values('id_edificio', 'nombre_edificio'))
        edificios_dict[str(c.id_sede)] = edif_list

    from django.db.models import Q
    profesores_all = Usuarios.objects.filter(
            Q(rol__icontains='profesor') | Q(rol__iexact='secretario_academico')
        ).exclude(rol__iexact='administrador')

    # Mallas para filtro SOLO admin (secretario NO ve filtro de mallas)
    mallas = Malla.objects.filter(activo=True).order_by('codigo') if rol == 'administrador' else []

    # Ordenar años: descendente por año, ascendente por semestre (2026-1, 2026-2, 2025-1, 2025-2...)
    def anio_sort_key(a):
        parts = str(a.anio).split('-')
        year = int(parts[0]) if parts[0].isdigit() else 0
        sem = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
        return (-year, sem)  # año descendente, semestre ascendente
    lista_anios_ordenados = sorted(lista_anios, key=anio_sort_key)

    # Determinar nombre a mostrar en la vista
    nombre_mostrar = nombre_usuario
    if es_vista_admin_profe and profesor_nombre_filtro:
        nombre_mostrar = profesor_nombre_filtro

    return render(request, 'salas_app/index.html', {
        'bloques': bloques,
        'salas': salas,
        'casas': casas,
        'edificios_json': json.dumps(edificios_dict),
        'nombre': nombre_mostrar,
        'reservas': reservas,
        'rol': rol,
        'lista_anios': lista_anios,
        'lista_anios_ordenados': lista_anios_ordenados,
        'anio_actual_obj': anio_obj,
        'lista_semestres': lista_semestres,
        'hoja_actual_obj': hoja_actual,
        'profesores_all': profesores_all,
        'mis_disponibilidades': mis_disponibilidades,
        'profesor_id_disponibilidad': target_usuario_id if es_vista_admin_profe else None,
        'es_vista_admin': False,
        'mallas': mallas,
        'profesor_id_url': profesor_id_url,
        'es_vista_admin_profe': es_vista_admin_profe,
        'profesor_nombre_filtro': profesor_nombre_filtro,
        'es_vista_solo_sala': es_vista_solo_sala,
        'sala_filtrada': sala_filtrada,
        'malla_id_url': malla_id_url,
    })

# --- CREAR RESERVA (MANUAL PROFESOR) ---
def crear_reserva(request):
    if request.method == 'POST':
        hoja_id = request.POST.get('hoja_id')
        hoja_obj = get_object_or_404(HojaSemestre, id=hoja_id)
        profesor_nombre = request.session.get('usuario_nombre')

        form = ReservaForm(request.POST, profesor_nombre=profesor_nombre, hoja=hoja_obj)
        if form.is_valid():
            form.save()
            messages.success(request, "Reserva creada correctamente.")
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, error)
    return redirect('home')


# --- CREAR RESERVA (ADMINISTRADOR GLOBAL) ---
def crear_reserva_administrativa(request):
    if request.method == 'POST':
        # SOLO administrador puede crear reservas admin (secretario NO)
        rol = str(request.session.get('usuario_rol', '')).lower()
        if rol != 'administrador':
            messages.error(request, "No tienes permisos para esta acción.")
            return redirect('home')

        hoja_id = request.POST.get('hoja_id')
        hoja_obj = get_object_or_404(HojaSemestre, id=hoja_id)

        form = ReservaAdminForm(request.POST, hoja=hoja_obj)
        if form.is_valid():
            form.save()
            messages.success(request, "Clase asignada correctamente.")
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, error)
    return redirect('home')

# --- ELIMINAR RESERVA ---
def eliminar_reserva(request, id_reserva):
    reserva = get_object_or_404(AsignacionesClases, id_asignacion=id_reserva)
    rol = str(request.session.get('usuario_rol', '')).lower()
    nombre_actual = request.session.get('usuario_nombre')

    # Guardar hoja y anio ANTES de borrar para redirigir al mismo lugar
    hoja_id = reserva.hoja_id
    anio_id = reserva.hoja.anio_id if reserva.hoja else None
    grupo_uuid = reserva.grupo_asignacion

    # Leer malla_id de GET (viene del JS confirmarEliminarDesdeModal)
    malla_id = request.GET.get('malla_id')
    if malla_id and malla_id.isdigit():
        malla_id = int(malla_id)
    else:
        malla_id = None

    # Solo administrador puede borrar CUALQUIER cosa
    # Secretario y profesor solo pueden borrar sus propias reservas
    if rol == 'administrador' or reserva.nombre_profesor == nombre_actual:
        if grupo_uuid:
            # ELIMINAR TODO EL GRUPO (2 teoría + 1 lab)
            count = AsignacionesClases.objects.filter(grupo_asignacion=grupo_uuid).count()
            AsignacionesClases.objects.filter(grupo_asignacion=grupo_uuid).delete()
            messages.success(request, f"¡Sección completa eliminada! ({count} bloques: Teoría + Lab)")
        else:
            # Registro antiguo sin grupo, solo borrar este
            reserva.delete()
            messages.success(request, "Clase eliminada correctamente.")
    else:
        messages.error(request, "No tienes permiso para borrar esta clase.")

    # Redirigir manteniendo hoja, anio y malla actuales
    from django.urls import reverse
    url = reverse('home')
    params = []
    if anio_id:
        params.append(f"anio_id={anio_id}")
    if hoja_id:
        params.append(f"hoja_id={hoja_id}")
    if malla_id:
        params.append(f"malla_id={malla_id}")
    if params:
        url += "?" + "&".join(params)
    return redirect(url)

# --- MOVER ASIGNACIÓN (DRAG & DROP) ---
@csrf_exempt
@require_POST
def mover_asignacion(request):
    """
    POST /horario/mover-asignacion/
    Body: {asignacion_id, nuevo_dia, nuevo_bloque_id}

    Mueve la UNIDAD completa de la sección a la que pertenece el bloque arrastrado:
    - Si arrastras un bloque de TEORÍA, se mueven los 2 bloques de teoría juntos.
    - Si arrastras el LAB (o una reserva), se mueven el lab y sus reservas juntos.
    Se conserva el desfase entre bloques y la sala. Todo o nada (transacción).
    """
    import json
    from django.db import transaction
    from django.http import JsonResponse
    from .models import AsignacionesClases, BloquesHorarios

    rol = str(request.session.get('usuario_rol', '')).lower()
    if rol != 'administrador':
        return JsonResponse({'status': 'error', 'message': 'Solo administradores pueden mover clases'}, status=403)

    def _tipo(nombre):
        n = (nombre or '').upper()
        if '(TEOR' in n:
            return 'T'
        if '(LAB' in n:
            return 'L'
        return 'O'

    try:
        data = json.loads(request.body.decode('utf-8'))
        asignacion_id = data.get('asignacion_id')
        nuevo_dia = data.get('nuevo_dia')
        nuevo_bloque_id = data.get('nuevo_bloque_id')

        if not all([asignacion_id, nuevo_dia, nuevo_bloque_id]):
            return JsonResponse({'status': 'error', 'message': 'Faltan parámetros requeridos'}, status=400)

        if nuevo_dia == 'Sabado':
            nuevo_dia = 'Sábado'
        dias_validos = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado']
        if nuevo_dia not in dias_validos:
            return JsonResponse({'status': 'error', 'message': 'Día no válido'}, status=400)

        try:
            asignacion = AsignacionesClases.objects.get(id_asignacion=asignacion_id)
        except AsignacionesClases.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Asignación no encontrada'}, status=404)

        bloques = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
        idx_por_id = {b.id_bloque: k for k, b in enumerate(bloques)}
        if int(nuevo_bloque_id) not in idx_por_id:
            return JsonResponse({'status': 'error', 'message': 'Bloque horario no válido'}, status=400)

        # --- Unidad a mover: mismo grupo + mismo tipo + mismo día de origen ---
        unidad = [asignacion]
        tipo = _tipo(asignacion.nombre_curso)
        if asignacion.grupo_asignacion and tipo in ('T', 'L'):
            unidad = [
                a for a in AsignacionesClases.objects.filter(
                    grupo_asignacion=asignacion.grupo_asignacion,
                    dia_semana=asignacion.dia_semana,
                )
                if _tipo(a.nombre_curso) == tipo
            ]
            if not any(a.id_asignacion == asignacion.id_asignacion for a in unidad):
                unidad.append(asignacion)

        ids_unidad = [a.id_asignacion for a in unidad]
        delta = idx_por_id[int(nuevo_bloque_id)] - idx_por_id[asignacion.id_bloque_id]

        # --- Calcular destinos y validar ---
        destinos = []
        for a in unidad:
            k = idx_por_id[a.id_bloque_id] + delta
            if k < 0 or k >= len(bloques):
                return JsonResponse({
                    'status': 'error',
                    'message': 'La clase asociada quedaría fuera del horario en esa posición'
                }, status=409)
            destinos.append((a, bloques[k]))

        for a, bloque_dest in destinos:
            if AsignacionesClases.objects.filter(
                hoja=a.hoja, id_sala=a.id_sala,
                dia_semana=nuevo_dia, id_bloque=bloque_dest
            ).exclude(id_asignacion__in=ids_unidad).exists():
                return JsonResponse({
                    'status': 'error',
                    'message': f'Ya hay una clase en esa celda (sala {a.id_sala.nombre_sala}, {nuevo_dia}, {bloque_dest.hora_inicio:%H:%M})'
                }, status=409)
            if a.id_profesor_asignado_id and AsignacionesClases.objects.filter(
                hoja=a.hoja, id_profesor_asignado_id=a.id_profesor_asignado_id,
                dia_semana=nuevo_dia, id_bloque=bloque_dest
            ).exclude(id_asignacion__in=ids_unidad).exists():
                return JsonResponse({
                    'status': 'error',
                    'message': 'El profesor ya tiene otra clase en ese bloque'
                }, status=409)

        # --- Aplicar (orden seguro para no chocar con la restricción única) ---
        destinos.sort(key=lambda x: idx_por_id[x[0].id_bloque_id], reverse=(delta > 0))
        movidos = []
        with transaction.atomic():
            for a, bloque_dest in destinos:
                a.dia_semana = nuevo_dia
                a.id_bloque = bloque_dest
                a.save()
                movidos.append({
                    'id': a.id_asignacion,
                    'dia': nuevo_dia,
                    'bloque_id': bloque_dest.id_bloque,
                })

        n = len(movidos)
        return JsonResponse({
            'status': 'ok',
            'message': 'Clase movida correctamente' if n == 1 else f'Se movieron {n} bloques asociados',
            'moved': movidos,
        })

    except json.JSONDecodeError:
        return JsonResponse({'status': 'error', 'message': 'JSON inválido'}, status=400)
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': f'Error interno: {str(e)}'}, status=500)

# --- MENÚ PRINCIPAL ---
def menu_principal(request):
    if 'usuario_id' not in request.session:
        return redirect('login')

    # 1. Obtenemos el rol en minúsculas (solo 3 roles: administrador, secretario_academico, profesor)
    rol_actual = str(request.session.get('usuario_rol', '')).lower()
    nombre_usuario = request.session.get('usuario_nombre')

    # 2. Asistente: ELIMINADO - ya no se usa
    mostrar_asistente = False

    # 3. Gestión de profesores: Admin Y Secretario
    es_administrador = (rol_actual == 'administrador')
    es_secretario = (rol_actual == 'secretario_academico')
    es_admin_o_secretario = es_administrador or es_secretario
    profesores = []
    if es_admin_o_secretario:
        profesores = Usuarios.objects.filter(rol__iexact='profesor').order_by('nombre_completo')

    return render(request, 'salas_app/menu_principal.html', {
        'nombre': nombre_usuario,
        'rol': rol_actual,
        'es_admin': es_admin_o_secretario,
        'es_administrador': es_administrador,
        'es_profesor': (rol_actual == 'profesor'),
        'es_secretario': es_secretario,
        'profesores': profesores,
        'mostrar_asistente': mostrar_asistente
    })

# --- ASISTENTE INTELIGENTE UNIFICADO (1 POST ATÓMICO) ---
# Busca bloques libres RESPETANDO la disponibilidad real del profe en TODO el año
# RESTRINGIDO: Solo accesible para profesores (secretario y admin usan tablero manual)
def asistente_unificado(request):
    if request.method == 'POST':
        # Verificar que sea profesor
        rol = str(request.session.get('usuario_rol', '')).lower()
        if rol != 'profesor':
            return JsonResponse({'status': 'error', 'message': 'No tienes permisos para esta acción.'})

        form = AsistenteForm(request.POST)
        if not form.is_valid():
            return JsonResponse({'status': 'error', 'message': 'Datos inválidos.'})

        # Obtener datos validados
        nombre_curso = form.cleaned_data['nombre_curso']
        cant_bloques = int(form.cleaned_data['cant_bloques'])
        necesita_lab = form.cleaned_data['check_lab']
        hoja_id = form.cleaned_data.get('hoja_id')
        profesor_nombre = request.session.get('usuario_nombre')
        usuario_id = request.session.get('usuario_id')

        # Determinar hoja destino
        if hoja_id:
            hoja_obj = get_object_or_404(HojaSemestre, id=hoja_id)
        else:
            hoja_obj = HojaSemestre.objects.first()

        if not hoja_obj:
            return JsonResponse({'status': 'error', 'message': 'No hay semestres creados en el sistema.'})

        # Año académico de la hoja (para validar disponibilidad en TODO el año)
        anio_obj = hoja_obj.anio

        # Obtener disponibilidad REAL del profe en TODO el año
        from .models import DisponibilidadDocente
        dispo_queryset = DisponibilidadDocente.objects.filter(
            id_usuario_id=usuario_id,
            id_anio=anio_obj
        )
        bloques_disponibles = set(
            (d.id_bloque_id, d.dia_semana) for d in dispo_queryset
        )

        if not bloques_disponibles:
            return JsonResponse({
                'status': 'error',
                'message': 'No tienes disponibilidad marcada en este año académico. Ve al Tablero Manual y marca tus bloques disponibles.'
            })

        dias = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado']
        bloques_lista = list(BloquesHorarios.objects.all().order_by('hora_inicio'))

        salas_teoria = Salas.objects.exclude(tipo_sala__icontains='Laboratorio')
        salas_lab = Salas.objects.filter(tipo_sala__icontains='Laboratorio')

        # Filtrar bloques candidatos que ESTÉN en la disponibilidad del profe
        bloques_candidatos_validos = []
        for i in range(len(bloques_lista) - cant_bloques + 1):
            bloque_grupo = bloques_lista[i:i + cant_bloques]
            # Verificar que TODOS los bloques del grupo estén disponibles para el profe
            # (asumimos mismo día para bloques consecutivos - se elige día después)
            # Para simplificar: probamos cada día con cada grupo de bloques
            for dia in dias:
                if all((b.id_bloque, dia) in bloques_disponibles for b in bloque_grupo):
                    bloques_candidatos_validos.append((dia, bloque_grupo))

        if not bloques_candidatos_validos:
            return JsonResponse({'status': 'error', 'message': 'No hay bloques consecutivos disponibles en tu horario marcado.'})

        # Buscar sala y día libre (aleatorio entre los válidos)
        random.shuffle(bloques_candidatos_validos)

        asignado_teoria = False
        sugerencia = {}

        for dia_t, bloques_grupo in bloques_candidatos_validos:
            if asignado_teoria:
                break
            # Probar salas de teoría
            salas_probar = list(salas_teoria)
            random.shuffle(salas_probar)
            for sala_t in salas_probar:
                # Verificar choque de sala en ESTE semestre (hoja)
                choque_sala = AsignacionesClases.objects.filter(
                    dia_semana=dia_t,
                    id_sala=sala_t,
                    id_bloque__in=[b.id_bloque for b in bloques_grupo],
                    hoja=hoja_obj
                ).exists()

                # Verificar choque de profe en TODO el año
                choque_profe = AsignacionesClases.objects.filter(
                    dia_semana=dia_t,
                    nombre_profesor=profesor_nombre,
                    id_bloque__in=[b.id_bloque for b in bloques_grupo],
                    hoja__anio=anio_obj
                ).exists()

                if not choque_sala and not choque_profe:
                    sugerencia = {
                        'curso': nombre_curso,
                        'dia_t': dia_t,
                        'sala_t_id': sala_t.id_sala,
                        'sala_t_nom': sala_t.nombre_sala,
                        'cant_t': cant_bloques,
                        'bloques_ids': [b.id_bloque for b in bloques_grupo],
                        'horas_txt': [b.hora_inicio.strftime('%H:%M') for b in bloques_grupo],
                        'hoja_id': hoja_obj.id
                    }
                    idx_ref = bloques_lista.index(bloques_grupo[0])
                    asignado_teoria = True
                    break

        if necesita_lab and asignado_teoria:
            asignado_lab = False
            # Buscar lab en día DIFERENTE y no adyacente a teoría
            bloques_lab_disponibles = [
                (dia, b) for dia in dias for b in bloques_lista
                if (b.id_bloque, dia) in bloques_disponibles
                and dia != sugerencia['dia_t']
                and bloques_lista.index(b) not in range(idx_ref - 1, idx_ref + cant_bloques + 1)
            ]
            random.shuffle(bloques_lab_disponibles)
            salas_lab_probar = list(salas_lab)
            random.shuffle(salas_lab_probar)

            for dia_l, bloque_l in bloques_lab_disponibles:
                if asignado_lab:
                    break
                for sala_l in salas_lab_probar:
                    choque_sala_l = AsignacionesClases.objects.filter(
                        dia_semana=dia_l, id_sala=sala_l, id_bloque=bloque_l, hoja=hoja_obj
                    ).exists()
                    choque_profe_l = AsignacionesClases.objects.filter(
                        dia_semana=dia_l, nombre_profesor=profesor_nombre, id_bloque=bloque_l, hoja__anio=anio_obj
                    ).exists()
                    if not choque_sala_l and not choque_profe_l:
                        sugerencia.update({
                            'dia_l': dia_l, 'bl_id': bloque_l.id_bloque,
                            'sala_l_id': sala_l.id_sala, 'sala_l_nom': sala_l.nombre_sala,
                            'hora_l': bloque_l.hora_inicio.strftime('%H:%M')
                        })
                        asignado_lab = True
                        break

        if asignado_teoria:
            # GUARDAR DIRECTAMENTE (atómico) - sin session temporal
            from django.db import transaction
            try:
                with transaction.atomic():
                    # Guardamos Teoría
                    for b_id in sugerencia['bloques_ids']:
                        AsignacionesClases.objects.create(
                            id_sala_id=sugerencia['sala_t_id'],
                            id_bloque_id=b_id,
                            dia_semana=sugerencia['dia_t'],
                            nombre_curso=sugerencia['curso'],
                            nombre_profesor=profesor_nombre,
                            hoja=hoja_obj
                        )
                    # Guardamos Lab
                    if 'dia_l' in sugerencia:
                        AsignacionesClases.objects.create(
                            id_sala_id=sugerencia['sala_l_id'],
                            id_bloque_id=sugerencia['bl_id'],
                            dia_semana=sugerencia['dia_l'],
                            nombre_curso=f"{sugerencia['curso']} (LAB)",
                            nombre_profesor=profesor_nombre,
                            hoja=hoja_obj
                        )
            except Exception as e:
                return JsonResponse({'status': 'error', 'message': f'Error al guardar: {str(e)}'})

            return JsonResponse({'status': 'ok', 'sugerencia': sugerencia, 'guardado': True})

        return JsonResponse({'status': 'error', 'message': 'No se hallaron cupos libres en ninguna sala.'})

    return redirect('menu_principal')
def eliminar_hoja_completa(request):
    if request.method == 'POST':
        # SOLO administrador puede eliminar hojas
        rol = str(request.session.get('usuario_rol', '')).lower()
        if rol != 'administrador':
            messages.error(request, "No tienes permisos para esta acción.")
            return redirect('home')

        hoja_id = request.POST.get('nombre_hoja')
        anio_id = None
        if hoja_id:
            hoja = HojaSemestre.objects.filter(id=hoja_id).first()
            if hoja:
                anio_id = hoja.anio_id
            HojaSemestre.objects.filter(id=hoja_id).delete()
            messages.success(request, "Semestre eliminado correctamente.")

    from django.urls import reverse
    url = reverse('home')
    if anio_id:
        url += f"?anio_id={anio_id}"
    return redirect(url)


def gestionar_anio_semestre(request):
    """Vista unificada para crear Año Académico o Semestre suelto"""
    if request.method == 'POST':
        rol = str(request.session.get('usuario_rol', '')).lower()
        # SOLO administrador
        if rol != 'administrador':
            messages.error(request, "No tienes permisos para esta acción.")
            return redirect('home')

        form = AnioSemestreForm(request.POST)
        if form.is_valid():
            modo = form.cleaned_data['modo']
            if modo == 'anio':
                anio_entero = form.cleaned_data['nuevo_anio']
                anio_1 = f"{anio_entero}-1"
                anio_2 = f"{anio_entero}-2"

                anio_obj_1 = AnioAcademico.objects.create(anio=anio_1)
                anio_obj_2 = AnioAcademico.objects.create(anio=anio_2)

                # Crear semestres automáticamente
                HojaSemestre.objects.create(nombre="1° Semestre", anio=anio_obj_1)
                HojaSemestre.objects.create(nombre="2° Semestre", anio=anio_obj_1)
                HojaSemestre.objects.create(nombre="1° Semestre", anio=anio_obj_2)
                HojaSemestre.objects.create(nombre="2° Semestre", anio=anio_obj_2)

                messages.success(request, f"Año {anio_entero} creado con sus 2 semestres (4 hojas) automáticamente.")
            elif modo == 'semestre':
                anio_obj = form.cleaned_data['anio_id']
                nombre_semestre = form.cleaned_data['nombre_semestre']
                HojaSemestre.objects.create(nombre=nombre_semestre, anio=anio_obj)
                messages.success(request, f"'{nombre_semestre}' creado en el año {anio_obj.anio}.")
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, error)
    return redirect('home')


@require_POST
def eliminar_anio_academico(request, anio_id):
    """Elimina un Año Académico y sus semestres asociados (solo si no tiene datos)"""
    rol = str(request.session.get('usuario_rol', '')).lower()
    if rol != 'administrador':
        messages.error(request, "No tienes permisos para esta acción.")
        return redirect('home')

    anio = get_object_or_404(AnioAcademico, pk=anio_id)

    # Verificar que no tenga semestres con datos
    hojas = HojaSemestre.objects.filter(anio=anio)

    # Verificar asignaciones
    asignaciones = AsignacionesClases.objects.filter(hoja__in=hojas)
    if asignaciones.exists():
        messages.error(request, f"No se puede eliminar {anio.anio}: tiene asignaciones de clases registradas.")
        return redirect('home')

    # Verificar disponibilidades
    dispo = DisponibilidadDocente.objects.filter(id_anio=anio)
    if dispo.exists():
        messages.error(request, f"No se puede eliminar {anio.anio}: tiene disponibilidades de profesores registradas.")
        return redirect('home')

    # Verificar si es el año activo
    if anio.activo:
        messages.error(request, f"No se puede eliminar {anio.anio}: es el período activo. Desactívalo primero.")
        return redirect('home')

    # Eliminar semestres primero (CASCADE no está en BD, hay que hacerlo manual)
    hojas.delete()

    # Guardar nombre para mensaje
    anio_nombre = anio.anio

    # Eliminar el año
    anio.delete()

    messages.success(request, f"Año {anio_nombre} eliminado correctamente.")
    return redirect('home')


def editar_reserva(request, id_reserva):
    if request.method == 'POST':
        reserva = get_object_or_404(AsignacionesClases, id_asignacion=id_reserva)
        # SOLO administrador puede editar
        rol = str(request.session.get('usuario_rol', '')).lower()
        if rol != 'administrador':
            messages.error(request, "No tienes permisos para esta acción.")
            return redirect('home')

        form = EditarReservaForm(request.POST, instance=reserva)
        if form.is_valid():
            # Verificar si se debe actualizar todo el grupo
            actualizar_grupo = request.POST.get('actualizar_grupo') == 'on'
            grupo_asignacion = request.POST.get('grupo_asignacion') or reserva.grupo_asignacion

            if actualizar_grupo and grupo_asignacion:
                # Actualizar todas las asignaciones del mismo grupo
                profesor_nuevo = form.cleaned_data.get('id_profesor_asignado')
                AsignacionesClases.objects.filter(grupo_asignacion=grupo_asignacion).update(
                    id_profesor_asignado=profesor_nuevo,
                    nombre_profesor=profesor_nuevo.nombre_completo if profesor_nuevo else 'SIN ASIGNAR'
                )
                messages.success(request, f"¡Profesor actualizado en TODO el grupo ({AsignacionesClases.objects.filter(grupo_asignacion=grupo_asignacion).count()} bloques: Teoría + Lab)!")
            else:
                form.save()
                messages.success(request, "¡Clase actualizada correctamente!")
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, error)
    return redirect('home')


def guardar_disponibilidad(request):
    if request.method == 'POST':
        form = DisponibilidadForm(request.POST)
        if form.is_valid():
            # Permitir que admin/secretario marquen disponibilidad de OTRO profesor
            # Si viene profesor_id en POST, usarlo; si no, usar usuario de sesión
            profesor_id = request.POST.get('profesor_id')
            if not profesor_id:
                profesor_id = request.session.get('usuario_id')

            dia = form.cleaned_data['dia']
            bloque_id = form.cleaned_data['bloque_id']
            anio_id = form.cleaned_data['anio_id']

            dispo, created = DisponibilidadDocente.objects.get_or_create(
                id_usuario_id=profesor_id,
                dia_semana=dia,
                id_bloque_id=bloque_id,
                id_anio_id=anio_id
            )

            if not created:
                dispo.delete()
                return JsonResponse({'status': 'ok', 'accion': 'borrado'})
            return JsonResponse({'status': 'ok', 'accion': 'creado'})
        else:
            return JsonResponse({'status': 'error', 'message': 'Datos inválidos'})

def obtener_disponibilidad_profe(request, profesor_id):
    from .models import DisponibilidadDocente
    anio_id = request.GET.get('anio_id')
    
    # Filtramos asegurando que sean enteros
    dispos = DisponibilidadDocente.objects.filter(
        id_usuario_id=int(profesor_id), 
        id_anio_id=int(anio_id)
    )
    
    # ... resto del código ...
    
    lista_dispo = [
        {'dia': d.dia_semana, 'bloque_id': d.id_bloque_id}
        for d in dispos
    ]

    return JsonResponse({'disponibles': lista_dispo})


# =============================================
# GENERADOR RÁPIDO DE HORARIOS (Solo Administrador)
# =============================================

def generador_rapido(request):
    """
    Vista principal del Generador Rápido.
    Solo accesible para rol == 'administrador'.
    """
    # 1. VALIDACIÓN DE ROL ESTRICTA
    rol = str(request.session.get('usuario_rol', '')).lower()
    if rol != 'administrador':
        messages.error(request, "Acceso denegado: Solo el Administrador puede usar el Generador Rápido.")
        return redirect('menu_principal')

    # 2. DATOS PARA SELECTS
    mallas = Malla.objects.filter(activo=True).order_by('codigo')
    anios = AnioAcademico.objects.all().order_by('-activo', '-anio')  # el activo primero

    anio_activo = AnioAcademico.objects.filter(activo=True).first()  # el año fijado (pin)

    context = {
        'mallas': mallas,
        'anios': anios,
        'anio_activo': anio_activo,
        'nombre': request.session.get('usuario_nombre'),
        'rol': rol,
    }

    # 3. POST: Generar horarios
    if request.method == 'POST':
        import json
        try:
            data = json.loads(request.body.decode('utf-8'))
            malla_id = int(data.get('malla_id'))
            semestre_id = int(data.get('semestre_id'))
            nivel = data.get('nivel')
            if nivel is not None:
                nivel = int(nivel)
            items = data.get('items', [])  # lista de dicts con config por asignatura

            if not items:
                return JsonResponse({'status': 'error', 'message': 'No hay asignaturas configuradas.'})

            # Llamar al servicio (usa nivel para determinar hoja: Nivel 5 -> 5° Semestre)
            from .services.generador_horarios import generar_horarios_masivo, GenerationError
            creadas = generar_horarios_masivo(malla_id, semestre_id, items, nivel)

            return JsonResponse({
                'status': 'ok',
                'message': f'✅ Generados {len(creadas)} bloques de horario correctamente.',
                'count': len(creadas)
            })

        except GenerationError as e:
            return JsonResponse({'status': 'error', 'message': str(e)})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': f'Error inesperado: {str(e)}'})

    return render(request, 'salas_app/generador_rapido.html', context)


def api_asignaturas_malla(request):
    """
    AJAX: Retorna asignaturas de una malla para un nivel/semestre.
    Filtra cursos reserva (se auto-agregan al marcar 'Requiere Lab').
    """
    if request.method == 'GET':
        malla_id = request.GET.get('malla_id')
        nivel = request.GET.get('nivel')
        semestre_id = request.GET.get('semestre_id')  # para obtener hoja

        if not malla_id or not nivel:
            return JsonResponse({'status': 'error', 'message': 'Faltan parámetros'})

        from .services.generador_horarios import obtener_asignaturas_malla_semestre, obtener_mallas_con_asignatura, _get_reserva_pair, _normalize_nombre
        from .models import Asignatura
        asignaturas = obtener_asignaturas_malla_semestre(int(malla_id), int(nivel))

        resultado = []
        # Obtener malla actual para incluirla en match
        from .models import Malla
        malla_actual = Malla.objects.filter(id_malla=int(malla_id)).first()

        for a in asignaturas:
            # Detectar si es curso reserva (para filtrarlo de la lista principal)
            nombre_upper = a.nombre.upper().strip()
            es_reserva = (
                nombre_upper.endswith('(R)') or
                nombre_upper.endswith('(RESERVA)') or
                nombre_upper.endswith(' RESERVA')
            )

            # Saltar cursos reserva - se auto-agregan con la lógica de reserva
            if es_reserva:
                continue

            # Buscar TODAS las mallas con esta asignatura (en cualquier nivel, para Match)
            mallas_match = obtener_mallas_con_asignatura(a.id_asignatura, int(nivel), None, mismo_nivel=False)  # Sin excluir, buscar en todos los niveles

            # Construir lista: malla actual primero, luego las demás
            mallas_lista = []
            if malla_actual and malla_actual in mallas_match:
                mallas_lista.append({'id': malla_actual.id_malla, 'codigo': malla_actual.codigo, 'nombre': malla_actual.nombre, 'es_actual': True})
                mallas_match_sin_actual = [m for m in mallas_match if m.id_malla != malla_actual.id_malla]
            else:
                mallas_match_sin_actual = mallas_match

            for m in mallas_match_sin_actual:
                mallas_lista.append({'id': m.id_malla, 'codigo': m.codigo, 'nombre': m.nombre, 'es_actual': False})

            # Verificar si tiene par reserva (para lógica automática de reserva)
            tiene_reserva = _get_reserva_pair(int(malla_id), int(nivel), a.id_asignatura) is not None

            resultado.append({
                'id': a.id_asignatura,
                'codigo': a.codigo,
                'nombre': a.nombre,
                'nivel': a.nivel,
                'mallas_match': mallas_lista,
                'tiene_reserva': tiene_reserva
            })

        return JsonResponse({'status': 'ok', 'asignaturas': resultado})

    return JsonResponse({'status': 'error', 'message': 'Método no permitido'})


# =============================================
# ASIGNACIÓN INTELIGENTE MANUAL (Admin) - NUEVO FLUJO
# =============================================

@require_POST
def crear_asignacion_inteligente(request):
    """
    POST /asignacion-inteligente/
    Crea asignación inteligente: 2 bloques teoría consecutivos + 1 lab opcional.
    Valida: malla obligatoria, asignatura pertenece a malla+nivel, disponibilidad profesor.
    """
    from django.db import transaction
    from .models import (
        AsignacionesClases, Asignatura, MallaAsignaturaSemestre,
        Salas, BloquesHorarios, HojaSemestre, DisponibilidadDocente, Usuarios
    )

    # 1. Obtener y validar datos
    hoja_id = request.POST.get('hoja_id')
    asignatura_id = request.POST.get('asignatura_id')
    profesor_id = request.POST.get('profesor_id')  # puede ser "sin_asignar" o ID
    sala_id = request.POST.get('sala_id')
    requiere_lab = request.POST.get('requiere_lab') in ('true', 'on', '1', True)
    try:
        num_reservas = int(request.POST.get('num_reservas', 0)) if requiere_lab else 0
    except (ValueError, TypeError):
        num_reservas = 0
    num_reservas = max(0, min(3, num_reservas))
    bloque_inicio_id = request.POST.get('bloque_inicio_id')
    dia = request.POST.get('dia')

    if not all([hoja_id, asignatura_id, profesor_id, sala_id, bloque_inicio_id, dia]):
        return JsonResponse({'status': 'error', 'message': 'Faltan parámetros requeridos'}, status=400)

    hoja = get_object_or_404(HojaSemestre, pk=hoja_id)
    anio = hoja.anio
    nivel = _nivel_desde_hoja(hoja)  # 1, 2, 3... según nombre hoja

    # 2. Validar malla seleccionada en header (viene en POST desde el modal)
    malla_id = request.POST.get('malla_id')
    if not malla_id:
        return JsonResponse({'status': 'error', 'message': 'Debe seleccionar una malla en el filtro superior'}, status=400)

    # 3. Validar que la asignatura pertenece a ESA malla + ESE nivel
    try:
        rel = MallaAsignaturaSemestre.objects.get(
            malla_id=malla_id,
            asignatura_id=asignatura_id,
            nivel=nivel
        )
    except MallaAsignaturaSemestre.DoesNotExist:
        return JsonResponse({'status': 'error', 'message': 'La asignatura no pertenece a la malla y nivel seleccionados'}, status=400)

    asignatura = rel.asignatura

    # 4. Validar disponibilidad del profesor (si no es "sin_asignar")
    if profesor_id != 'sin_asignar':
        try:
            profesor = Usuarios.objects.get(pk=profesor_id)
        except Usuarios.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Profesor no encontrado'}, status=400)

        # Necesita disponibilidad en AMBOS bloques teoría
        bloques_necesarios = _obtener_bloques_consecutivos(bloque_inicio_id)
        if len(bloques_necesarios) != 2:
            return JsonResponse({'status': 'error', 'message': 'No hay bloque consecutivo disponible'}, status=400)

        dispo_ok = DisponibilidadDocente.objects.filter(
            id_usuario=profesor,
            dia_semana=dia,
            id_bloque__in=[b.id_bloque for b in bloques_necesarios],
            id_anio=anio
        ).count() == 2

        if not dispo_ok:
            return JsonResponse({
                'status': 'error',
                'message': f'Profesor no disponible en {dia} bloques {bloques_necesarios[0].etiqueta}-{bloques_necesarios[1].etiqueta}'
            }, status=409)

        nombre_profesor = profesor.nombre_completo
        id_profesor_asignado = profesor
    else:
        nombre_profesor = "SIN ASIGNAR"
        id_profesor_asignado = None

    # 5. Validar sala teoría (permitir cualquier tipo; labs también pueden usarse para teoría si el admin lo decide)
    sala_teoria = get_object_or_404(Salas, pk=sala_id)

    # 6. Verificar que las celdas están libres
    bloques_necesarios = _obtener_bloques_consecutivos(bloque_inicio_id)
    if len(bloques_necesarios) != 2:
        return JsonResponse({'status': 'error', 'message': 'No hay bloque consecutivo disponible'}, status=400)

    # Verificar ocupación teoría
    for b in bloques_necesarios:
        if AsignacionesClases.objects.filter(
            hoja=hoja, id_sala=sala_teoria, dia_semana=dia, id_bloque=b
        ).exists():
            return JsonResponse({'status': 'error', 'message': f'La sala ya está ocupada en {dia} {b.etiqueta}'}, status=409)

    # 7. Crear en transacción atómica
    try:
        with transaction.atomic():
            import uuid
            color = _color_por_asignatura(asignatura.id_asignatura)
            creadas = []
            # Generar UUID único para este grupo (2 teoría + 1 lab)
            # Generar UUID único para este grupo (2 teoría + 1 lab)
            grupo_uuid = uuid.uuid4()

            # Calcular NRC secuencial real desde la BD para esta asignatura y malla en la hoja
            prefijo = f"{asignatura.nombre} ({rel.malla.codigo})"
            ultimo_nrc = AsignacionesClases.objects.filter(
                hoja=hoja,
                nombre_curso__startswith=prefijo
            ).aggregate(Max('nrc'))['nrc__max'] or 0
            nrc_real = ultimo_nrc + 1

            # Teoría: 2 bloques consecutivos
            for b in bloques_necesarios:
                a = AsignacionesClases.objects.create(
                    id_sala=sala_teoria,
                    id_bloque=b,
                    dia_semana=dia,
                    nombre_curso=f"{asignatura.nombre} ({rel.malla.codigo}) (Teoría)\nNRC{nrc_real}",
                    nombre_profesor=nombre_profesor,
                    id_profesor_asignado=id_profesor_asignado,
                    hoja=hoja,
                    color_hex=color,
                    grupo_asignacion=grupo_uuid,
                    nrc=nrc_real,
                )
                creadas.append(a.id_asignacion)

            # Lab opcional
            if requiere_lab:
                # Pasar profesor_id para validar disponibilidad en lab (si no es "sin_asignar")
                prof_id_para_lab = profesor_id if profesor_id != 'sin_asignar' else None
                sala_lab = _buscar_sala_lab_libre(hoja, dia, bloques_necesarios, anio, prof_id_para_lab)
                if not sala_lab:
                    if prof_id_para_lab:
                        raise Exception('No hay sala de laboratorio disponible para el profesor seleccionado (verifique su disponibilidad en días/bloques no adyacentes a teoría)')
                    raise Exception('No hay sala de laboratorio disponible en ningún día (no adyacente a teoría)')

                b_lab = _buscar_bloque_lab_libre(hoja, dia, sala_lab, bloques_necesarios, anio, prof_id_para_lab)
                if not b_lab:
                    if prof_id_para_lab:
                        raise Exception('No hay bloque de laboratorio libre para el profesor seleccionado (verifique su disponibilidad en días/bloques no adyacentes a teoría)')
                    raise Exception('No hay bloque de laboratorio libre en ningún día (no adyacente a teoría)')

                # Usar el día y bloque que eligió la búsqueda (puede ser otro día)
                dia_lab = getattr(sala_lab, '_dia_lab_elegido', dia)

                a_lab = AsignacionesClases.objects.create(
                    id_sala=sala_lab,
                    id_bloque=b_lab,
                    dia_semana=dia_lab,
                    nombre_curso=f"{asignatura.nombre} ({rel.malla.codigo}) (Lab)\nNRC{nrc_real}",
                    nombre_profesor=nombre_profesor,
                    id_profesor_asignado=id_profesor_asignado,
                    hoja=hoja,
                    color_hex=color,
                    grupo_asignacion=grupo_uuid,
                    nrc=nrc_real,
                )
                creadas.append(a_lab.id_asignacion)

                # Bloques extra de reserva de laboratorio (consecutivos, misma sala y mismo día)
                if num_reservas > 0:
                    bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
                    idx_lab = next((i for i, b in enumerate(bloques_ordenados) if b.id_bloque == b_lab.id_bloque), None)
                    if idx_lab is not None:
                        for k in range(1, num_reservas + 1):
                            if idx_lab + k >= len(bloques_ordenados):
                                break
                            b_res = bloques_ordenados[idx_lab + k]
                            sufijo_res = "(Lab Reserva)" if num_reservas == 1 else f"(Lab Reserva {k})"
                            a_res = AsignacionesClases.objects.create(
                                id_sala=sala_lab,
                                id_bloque=b_res,
                                dia_semana=dia_lab,
                                nombre_curso=f"{asignatura.nombre} ({rel.malla.codigo}) {sufijo_res}\nNRC{nrc_real}",
                                nombre_profesor=nombre_profesor,
                                id_profesor_asignado=id_profesor_asignado,
                                hoja=hoja,
                                color_hex=color,
                                grupo_asignacion=grupo_uuid,
                                nrc=nrc_real,
                            )
                            creadas.append(a_res.id_asignacion)

                # Bloques extra de reserva de laboratorio (consecutivos, misma sala y mismo día)
                if num_reservas > 0:
                    bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
                    idx_lab = next((i for i, b in enumerate(bloques_ordenados) if b.id_bloque == b_lab.id_bloque), None)
                    if idx_lab is not None:
                        for k in range(1, num_reservas + 1):
                            if idx_lab + k >= len(bloques_ordenados):
                                break
                            b_res = bloques_ordenados[idx_lab + k]
                            sufijo_res = "(Lab Reserva)" if num_reservas == 1 else f"(Lab Reserva {k})"
                            a_res = AsignacionesClases.objects.create(
                                id_sala=sala_lab,
                                id_bloque=b_res,
                                dia_semana=dia_lab,
                                nombre_curso=f"{asignatura.nombre} ({rel.malla.codigo}) {sufijo_res}\nNRC{nrc_real}",
                                nombre_profesor=nombre_profesor,
                                id_profesor_asignado=id_profesor_asignado,
                                hoja=hoja,
                                color_hex=color,
                                grupo_asignacion=grupo_uuid,
                                nrc=nrc_real,
                            )
                            creadas.append(a_res.id_asignacion)

                # Bloques extra de reserva de laboratorio (consecutivos, misma sala y mismo día)
                if num_reservas > 0:
                    bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
                    idx_lab = next((i for i, b in enumerate(bloques_ordenados) if b.id_bloque == b_lab.id_bloque), None)
                    if idx_lab is not None:
                        for k in range(1, num_reservas + 1):
                            if idx_lab + k >= len(bloques_ordenados):
                                break
                            b_res = bloques_ordenados[idx_lab + k]
                            sufijo_res = "(Lab Reserva)" if num_reservas == 1 else f"(Lab Reserva {k})"
                            a_res = AsignacionesClases.objects.create(
                                id_sala=sala_lab,
                                id_bloque=b_res,
                                dia_semana=dia_lab,
                                nombre_curso=f"{asignatura.nombre} ({rel.malla.codigo}) {sufijo_res}\nNRC{nrc_real}",
                                nombre_profesor=nombre_profesor,
                                id_profesor_asignado=id_profesor_asignado,
                                hoja=hoja,
                                color_hex=color,
                                grupo_asignacion=grupo_uuid,
                                nrc=nrc_real,
                            )
                            creadas.append(a_res.id_asignacion)

                # Bloques extra de reserva de laboratorio (consecutivos, misma sala y mismo día)
                if num_reservas > 0:
                    bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
                    idx_lab = next((i for i, b in enumerate(bloques_ordenados) if b.id_bloque == b_lab.id_bloque), None)
                    if idx_lab is not None:
                        for k in range(1, num_reservas + 1):
                            if idx_lab + k >= len(bloques_ordenados):
                                break
                            b_res = bloques_ordenados[idx_lab + k]
                            sufijo_res = "(Lab Reserva)" if num_reservas == 1 else f"(Lab Reserva {k})"
                            a_res = AsignacionesClases.objects.create(
                                id_sala=sala_lab,
                                id_bloque=b_res,
                                dia_semana=dia_lab,
                                nombre_curso=f"{asignatura.nombre} ({rel.malla.codigo}) {sufijo_res}\nNRC{nrc_real}",
                                nombre_profesor=nombre_profesor,
                                id_profesor_asignado=id_profesor_asignado,
                                hoja=hoja,
                                color_hex=color,
                                grupo_asignacion=grupo_uuid,
                                nrc=nrc_real,
                            )
                            creadas.append(a_res.id_asignacion)

                # Bloques extra de reserva de laboratorio (consecutivos, misma sala y mismo día)
                if num_reservas > 0:
                    bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
                    idx_lab = next((i for i, b in enumerate(bloques_ordenados) if b.id_bloque == b_lab.id_bloque), None)
                    if idx_lab is not None:
                        for k in range(1, num_reservas + 1):
                            if idx_lab + k >= len(bloques_ordenados):
                                break
                            b_res = bloques_ordenados[idx_lab + k]
                            sufijo_res = "(Lab Reserva)" if num_reservas == 1 else f"(Lab Reserva {k})"
                            a_res = AsignacionesClases.objects.create(
                                id_sala=sala_lab,
                                id_bloque=b_res,
                                dia_semana=dia_lab,
                                nombre_curso=f"{asignatura.nombre} ({rel.malla.codigo}) {sufijo_res}\nNRC{nrc_real}",
                                nombre_profesor=nombre_profesor,
                                id_profesor_asignado=id_profesor_asignado,
                                hoja=hoja,
                                color_hex=color,
                                grupo_asignacion=grupo_uuid,
                                nrc=nrc_real,
                            )
                            creadas.append(a_res.id_asignacion)

                # Bloques extra de reserva de laboratorio (consecutivos, misma sala y mismo día)
                if num_reservas > 0:
                    bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
                    idx_lab = next((i for i, b in enumerate(bloques_ordenados) if b.id_bloque == b_lab.id_bloque), None)
                    if idx_lab is not None:
                        for k in range(1, num_reservas + 1):
                            if idx_lab + k >= len(bloques_ordenados):
                                break
                            b_res = bloques_ordenados[idx_lab + k]
                            sufijo_res = "(Lab Reserva)" if num_reservas == 1 else f"(Lab Reserva {k})"
                            a_res = AsignacionesClases.objects.create(
                                id_sala=sala_lab,
                                id_bloque=b_res,
                                dia_semana=dia_lab,
                                nombre_curso=f"{asignatura.nombre} ({rel.malla.codigo}) {sufijo_res}\nNRC{nrc_real}",
                                nombre_profesor=nombre_profesor,
                                id_profesor_asignado=id_profesor_asignado,
                                hoja=hoja,
                                color_hex=color,
                                grupo_asignacion=grupo_uuid,
                                nrc=nrc_real,
                            )
                            creadas.append(a_res.id_asignacion)

                # Bloques extra de reserva de laboratorio (consecutivos, misma sala y mismo día)
                if num_reservas > 0:
                    bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
                    idx_lab = next((i for i, b in enumerate(bloques_ordenados) if b.id_bloque == b_lab.id_bloque), None)
                    if idx_lab is not None:
                        for k in range(1, num_reservas + 1):
                            if idx_lab + k >= len(bloques_ordenados):
                                break
                            b_res = bloques_ordenados[idx_lab + k]
                            sufijo_res = "(Lab Reserva)" if num_reservas == 1 else f"(Lab Reserva {k})"
                            a_res = AsignacionesClases.objects.create(
                                id_sala=sala_lab,
                                id_bloque=b_res,
                                dia_semana=dia_lab,
                                nombre_curso=f"{asignatura.nombre} ({rel.malla.codigo}) {sufijo_res}\nNRC{nrc_real}",
                                nombre_profesor=nombre_profesor,
                                id_profesor_asignado=id_profesor_asignado,
                                hoja=hoja,
                                color_hex=color,
                                grupo_asignacion=grupo_uuid,
                                nrc=nrc_real,
                            )
                            creadas.append(a_res.id_asignacion)

        return JsonResponse({
            'status': 'ok',
            'message': f'✅ Asignación creada: {len(creadas)} bloques',
            'creadas': creadas,
            'grupo_asignacion': str(grupo_uuid)
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'status': 'error', 'message': str(e), 'traceback': traceback.format_exc()}, status=500)


def _nivel_desde_hoja(hoja):
    """Extrae nivel del nombre de hoja: '3° Semestre' -> 3"""
    import re
    match = re.search(r'(\d+)', hoja.nombre)
    return int(match.group(1)) if match else 1


def _obtener_bloques_consecutivos(bloque_inicio_id):
    """Retorna lista [bloque_inicio, bloque_siguiente] o [] si no hay consecutivo"""
    from .models import BloquesHorarios
    bloques = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
    for i, b in enumerate(bloques):
        if b.id_bloque == int(bloque_inicio_id):
            if i + 1 < len(bloques):
                return [b, bloques[i + 1]]
            return []
    return []


def _buscar_sala_lab_libre(hoja, dia_teoria, bloques_teoria, anio, profesor_id=None):
    """
    Busca sala tipo Laboratorio libre en CUALQUIER día (Lun-Sáb),
    en un bloque NO adyacente a los bloques de teoría.
    Si se proporciona profesor_id, filtra por disponibilidad del profesor.
    Prioridad:
    - Caso A: Días donde el profesor TIENE disponibilidad (y no es el día de teoría)
    - Caso B: Día de teoría (si profesor disponible en bloques no adyacentes)
    - Caso C: Cualquier otro día
    """
    from .models import Salas, AsignacionesClases, BloquesHorarios, DisponibilidadDocente, Usuarios
    import random

    salas_lab = list(Salas.objects.filter(tipo_sala__iexact='Laboratorio'))
    if not salas_lab:
        return None

    # Bloques prohibidos: los 2 de teoría + adyacentes (antes y después)
    # SOLO aplican al día de teoría (para evitar lab adyacente a teoría en MISMO día)
    indices_prohibidos_teoria = {
        bloques_teoria[0].id_bloque - 1, bloques_teoria[0].id_bloque,
        bloques_teoria[1].id_bloque, bloques_teoria[1].id_bloque + 1
    }
    bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
    dias_semana = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado']

    # Si hay profesor_id válido, obtener su disponibilidad y conflictos
    profesor_disponibilidad = set()
    profesor_conflictos = set()
    if profesor_id and profesor_id != 'sin_asignar':
        try:
            profesor = Usuarios.objects.get(pk=profesor_id)
            # Disponibilidad del profesor en este año
            dispo_qs = DisponibilidadDocente.objects.filter(
                id_usuario=profesor, id_anio=anio
            ).values('dia_semana', 'id_bloque')
            for d in dispo_qs:
                profesor_disponibilidad.add((d['dia_semana'], d['id_bloque']))

            # Conflictos: asignaciones existentes del profesor en esta hoja
            conflictos_qs = AsignacionesClases.objects.filter(
                hoja=hoja, id_profesor_asignado=profesor
            ).values('dia_semana', 'id_bloque')
            for c in conflictos_qs:
                profesor_conflictos.add((c['dia_semana'], c['id_bloque']))
        except Usuarios.DoesNotExist:
            pass

    # Prioridad de días
    dias_ordenados = []
    if profesor_id and profesor_id != 'sin_asignar':
        # Días con disponibilidad del profesor (excluyendo día de teoría)
        # En días DISTINTOS al de teoría, NO aplicar indices_prohibidos_teoria
        dias_con_dispo = set()
        for dia, bloque in profesor_disponibilidad:
            if dia != dia_teoria:
                # En otros días, cualquier bloque disponible sirve
                dias_con_dispo.add(dia)
            else:
                # En día de teoría, solo bloques NO adyacentes
                if bloque not in indices_prohibidos_teoria:
                    dias_con_dispo.add(dia)

        # Orden: días con dispo primero (aleatorio), luego día teoría, luego resto
        dias_lista_con_dispo = list(dias_con_dispo)
        random.shuffle(dias_lista_con_dispo)
        dias_ordenados.extend(dias_lista_con_dispo)

        # Día de teoría (si no está ya)
        if dia_teoria not in dias_ordenados:
            dias_ordenados.append(dia_teoria)

        # Resto de días
        for d in dias_semana:
            if d not in dias_ordenados:
                dias_ordenados.append(d)
    else:
        # Sin profesor: orden aleatorio normal
        dias_ordenados = dias_semana[:]
        random.shuffle(dias_ordenados)

    random.shuffle(salas_lab)

    for sala in salas_lab:
        for dia in dias_ordenados:
            for b in bloques_ordenados:
                # Solo aplicar bloques prohibidos en el día de teoría
                if dia == dia_teoria and b.id_bloque in indices_prohibidos_teoria:
                    continue

                # Verificar disponibilidad de sala
                if AsignacionesClases.objects.filter(
                    hoja=hoja, id_sala=sala, dia_semana=dia, id_bloque=b
                ).exists():
                    continue

                # Si hay profesor, validar disponibilidad y conflictos
                if profesor_id and profesor_id != 'sin_asignar':
                    if (dia, b.id_bloque) not in profesor_disponibilidad:
                        continue
                    if (dia, b.id_bloque) in profesor_conflictos:
                        continue

                # Guardar el día elegido para que _buscar_bloque_lab_libre lo use
                sala._dia_lab_elegido = dia
                return sala
    return None


def _buscar_bloque_lab_libre(hoja, dia_teoria, sala_lab, bloques_teoria, anio, profesor_id=None):
    """
    Busca bloque libre en sala_lab, en CUALQUIER día (usando el día que eligió _buscar_sala_lab_libre),
    en un bloque NO adyacente a teoría.
    Si se proporciona profesor_id, filtra por disponibilidad del profesor.
    """
    from .models import BloquesHorarios, AsignacionesClases, DisponibilidadDocente, Usuarios

    # Bloques prohibidos: los 2 de teoría + adyacentes (antes y después)
    # SOLO aplican al día de teoría (para evitar lab adyacente a teoría en MISMO día)
    indices_prohibidos_teoria = {
        bloques_teoria[0].id_bloque - 1, bloques_teoria[0].id_bloque,
        bloques_teoria[1].id_bloque, bloques_teoria[1].id_bloque + 1
    }
    bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))

    # Usar el día que se eligió al buscar la sala (guardado en _dia_lab_elegido)
    dia_lab = getattr(sala_lab, '_dia_lab_elegido', dia_teoria)

    # Si hay profesor_id válido, obtener su disponibilidad y conflictos para este día/bloque
    profesor_disponibilidad = set()
    profesor_conflictos = set()
    if profesor_id and profesor_id != 'sin_asignar':
        try:
            profesor = Usuarios.objects.get(pk=profesor_id)
            dispo_qs = DisponibilidadDocente.objects.filter(
                id_usuario=profesor, id_anio=anio
            ).values('dia_semana', 'id_bloque')
            for d in dispo_qs:
                profesor_disponibilidad.add((d['dia_semana'], d['id_bloque']))

            conflictos_qs = AsignacionesClases.objects.filter(
                hoja=hoja, id_profesor_asignado=profesor
            ).values('dia_semana', 'id_bloque')
            for c in conflictos_qs:
                profesor_conflictos.add((c['dia_semana'], c['id_bloque']))
        except Usuarios.DoesNotExist:
            pass

    for b in bloques_ordenados:
        # Solo aplicar bloques prohibidos en el día de teoría
        if dia_lab == dia_teoria and b.id_bloque in indices_prohibidos_teoria:
            continue
        if AsignacionesClases.objects.filter(
            hoja=hoja, id_sala=sala_lab, dia_semana=dia_lab, id_bloque=b
        ).exists():
            continue

        # Si hay profesor, validar disponibilidad y conflictos
        if profesor_id and profesor_id != 'sin_asignar':
            if (dia_lab, b.id_bloque) not in profesor_disponibilidad:
                continue
            if (dia_lab, b.id_bloque) in profesor_conflictos:
                continue

        # Guardar día del lab para usar en la creación
        sala_lab._bloque_lab_elegido = b
        sala_lab._dia_lab_elegido = dia_lab
        return b
    return None


def _color_por_asignatura(asignatura_id):
    """Genera color determinista por ID de asignatura"""
    hash_val = hash(asignatura_id)
    r = (hash_val & 0xFF0000) >> 16
    g = (hash_val & 0x00FF00) >> 8
    b = hash_val & 0x0000FF
    return f'#{r:02x}{g:02x}{b:02x}'


def api_lab_preview(request):
    """
    GET /api/lab-preview/?hoja_id=X&dia=Y&bloque_inicio_id=Z&anio_id=W&profesor_id=P (opcional)
    Retorna preview de qué día/bloque usaría el algoritmo para el laboratorio.
    Si se proporciona profesor_id, filtra por disponibilidad del profesor.
    """
    from .models import HojaSemestre, Salas, BloquesHorarios, AsignacionesClases, DisponibilidadDocente, Usuarios
    import random

    hoja_id = request.GET.get('hoja_id')
    dia_teoria = request.GET.get('dia')
    bloque_inicio_id = request.GET.get('bloque_inicio_id')
    anio_id = request.GET.get('anio_id')
    profesor_id = request.GET.get('profesor_id')  # opcional

    if not all([hoja_id, dia_teoria, bloque_inicio_id, anio_id]):
        return JsonResponse({'status': 'error', 'message': 'Faltan parámetros'}, status=400)

    try:
        hoja = HojaSemestre.objects.get(pk=hoja_id)
        anio = hoja.anio
    except HojaSemestre.DoesNotExist:
        return JsonResponse({'status': 'error', 'message': 'Hoja no encontrada'}, status=404)

    # Obtener bloques consecutivos (teoría)
    bloques = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
    bloques_teoria = []
    for i, b in enumerate(bloques):
        if b.id_bloque == int(bloque_inicio_id):
            if i + 1 < len(bloques):
                bloques_teoria = [b, bloques[i + 1]]
            break

    if len(bloques_teoria) != 2:
        return JsonResponse({'status': 'ok', 'preview': None})

    # Bloques prohibidos: los 2 de teoría + adyacentes (antes y después)
    # SOLO aplican al día de teoría (para evitar lab adyacente a teoría en MISMO día)
    indices_prohibidos_teoria = {
        bloques_teoria[0].id_bloque - 1, bloques_teoria[0].id_bloque,
        bloques_teoria[1].id_bloque, bloques_teoria[1].id_bloque + 1
    }
    bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
    dias_semana = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado']

    salas_lab = list(Salas.objects.filter(tipo_sala__iexact='Laboratorio'))
    if not salas_lab:
        return JsonResponse({'status': 'ok', 'preview': None})

    # Si hay profesor_id válido, obtener su disponibilidad y conflictos
    profesor_disponibilidad = set()
    profesor_conflictos = set()
    if profesor_id and profesor_id != 'sin_asignar':
        try:
            profesor = Usuarios.objects.get(pk=profesor_id)
            # Disponibilidad del profesor en este año
            dispo_qs = DisponibilidadDocente.objects.filter(
                id_usuario=profesor, id_anio=anio
            ).values('dia_semana', 'id_bloque')
            for d in dispo_qs:
                profesor_disponibilidad.add((d['dia_semana'], d['id_bloque']))

            # Conflictos: asignaciones existentes del profesor en esta hoja
            # (evitar doble booking en mismo día/bloque)
            conflictos_qs = AsignacionesClases.objects.filter(
                hoja=hoja, id_profesor_asignado=profesor
            ).values('dia_semana', 'id_bloque')
            for c in conflictos_qs:
                profesor_conflictos.add((c['dia_semana'], c['id_bloque']))
        except Usuarios.DoesNotExist:
            pass  # Si no existe, ignorar filtro de profesor

    # Prioridad de días:
    # Caso A: Días donde el profesor TIENE disponibilidad (y no es el día de teoría)
    # Caso B: Día de teoría (si profesor disponible en bloques no adyacentes)
    # Caso C: Cualquier otro día

    dias_ordenados = []
    if profesor_id and profesor_id != 'sin_asignar':
        # Días con disponibilidad del profesor (excluyendo día de teoría)
        # En días DISTINTOS al de teoría, NO aplicar indices_prohibidos_teoria
        dias_con_dispo = set()
        for dia, bloque in profesor_disponibilidad:
            if dia != dia_teoria:
                # En otros días, cualquier bloque disponible sirve
                dias_con_dispo.add(dia)
            else:
                # En día de teoría, solo bloques NO adyacentes
                if bloque not in indices_prohibidos_teoria:
                    dias_con_dispo.add(dia)

        # Orden: días con dispo primero (aleatorio), luego día teoría, luego resto
        dias_lista_con_dispo = list(dias_con_dispo)
        random.shuffle(dias_lista_con_dispo)
        dias_ordenados.extend(dias_lista_con_dispo)

        # Día de teoría (si no está ya)
        if dia_teoria not in dias_ordenados:
            dias_ordenados.append(dia_teoria)

        # Resto de días
        for d in dias_semana:
            if d not in dias_ordenados:
                dias_ordenados.append(d)
    else:
        # Sin profesor: orden aleatorio normal
        dias_ordenados = dias_semana[:]
        random.shuffle(dias_ordenados)

    random.shuffle(salas_lab)

    for sala in salas_lab:
        for dia in dias_ordenados:
            for b in bloques_ordenados:
                # Solo aplicar bloques prohibidos en el día de teoría
                if dia == dia_teoria and b.id_bloque in indices_prohibidos_teoria:
                    continue

                # Verificar disponibilidad de sala
                if AsignacionesClases.objects.filter(
                    hoja=hoja, id_sala=sala, dia_semana=dia, id_bloque=b
                ).exists():
                    continue

                # Si hay profesor, validar disponibilidad y conflictos
                if profesor_id and profesor_id != 'sin_asignar':
                    # Debe tener disponibilidad en este día/bloque
                    if (dia, b.id_bloque) not in profesor_disponibilidad:
                        continue
                    # No debe tener conflicto (otra clase en mismo día/bloque)
                    if (dia, b.id_bloque) in profesor_conflictos:
                        continue

                # Determinar caso para logging/debug
                caso = 'C'
                if profesor_id and profesor_id != 'sin_asignar':
                    if dia != dia_teoria and (dia, b.id_bloque) in profesor_disponibilidad:
                        caso = 'A'
                    elif dia == dia_teoria and (dia, b.id_bloque) in profesor_disponibilidad:
                        caso = 'B'

                return JsonResponse({
                    'status': 'ok',
                    'preview': {
                        'dia': dia,
                        'bloque_id': b.id_bloque,
                        'bloque_etiqueta': b.etiqueta,
                        'sala': sala.nombre_sala,
                        'caso': caso
                    }
                })

    return JsonResponse({'status': 'ok', 'preview': None, 'message': 'Sin disponibilidad para laboratorio con los criterios actuales'})


def api_asignaturas_malla_nivel(request):
    """
    GET /api/asignaturas-malla-nivel/?malla_id=X&nivel=Y
    Retorna SOLO asignaturas de ESA malla en ESE nivel.
    """
    malla_id = request.GET.get('malla_id')
    nivel = request.GET.get('nivel')

    if not malla_id or not nivel:
        return JsonResponse({'status': 'error', 'message': 'Faltan malla_id o nivel'}, status=400)

    from .models import MallaAsignaturaSemestre, Asignatura
    rels = MallaAsignaturaSemestre.objects.filter(
        malla_id=malla_id,
        nivel=int(nivel)
    ).select_related('asignatura').order_by('asignatura__codigo')

    asignaturas = [
        {'id': r.asignatura.id_asignatura, 'codigo': r.asignatura.codigo, 'nombre': r.asignatura.nombre}
        for r in rels
    ]

    return JsonResponse({'status': 'ok', 'asignaturas': asignaturas})


@require_POST
def api_validar_disponibilidad(request):
    """
    POST /api/validar-disponibilidad/
    Body: {profesor_id, dia, bloque_inicio_id, anio_id}
    Valida disponibilidad en bloque_inicio Y bloque_inicio+1 (2 consecutivos).
    """
    import json
    from .models import DisponibilidadDocente, BloquesHorarios, Usuarios

    try:
        data = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'status': 'error', 'message': 'JSON inválido'}, status=400)

    profesor_id = data.get('profesor_id')
    dia = data.get('dia')
    bloque_inicio_id = data.get('bloque_inicio_id')
    anio_id = data.get('anio_id')

    if not all([profesor_id, dia, bloque_inicio_id, anio_id]):
        return JsonResponse({'status': 'error', 'message': 'Faltan parámetros'}, status=400)

    if profesor_id == 'sin_asignar':
        return JsonResponse({'status': 'ok', 'disponible': True})

    # Obtener los 2 bloques consecutivos
    bloques = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
    bloques_necesarios = []
    for i, b in enumerate(bloques):
        if b.id_bloque == int(bloque_inicio_id):
            if i + 1 < len(bloques):
                bloques_necesarios = [b, bloques[i + 1]]
            break

    if len(bloques_necesarios) != 2:
        return JsonResponse({'status': 'error', 'message': 'No hay bloque consecutivo'}, status=400)

    # Validar disponibilidad en AMBOS bloques
    dispo = DisponibilidadDocente.objects.filter(
        id_usuario_id=profesor_id,
        dia_semana=dia,
        id_bloque__in=[b.id_bloque for b in bloques_necesarios],
        id_anio_id=anio_id
    ).count()

    disponible = (dispo == 2)
    mensaje = 'Disponible en ambos bloques' if disponible else 'No disponible en uno o ambos bloques'

    return JsonResponse({
        'status': 'ok',
        'disponible': disponible,
        'mensaje': mensaje,
        'bloques_requeridos': [b.etiqueta for b in bloques_necesarios]
    })


# =============================================
# APIs ADICIONALES PARA ASIGNACIÓN INTELIGENTE
# =============================================

def api_hoja_info(request):
    """
    GET /api/hoja-info/?hoja_id=X
    Retorna anio_id y nivel de una hoja.
    """
    hoja_id = request.GET.get('hoja_id')
    if not hoja_id:
        return JsonResponse({'status': 'error', 'message': 'Falta hoja_id'}, status=400)

    from .models import HojaSemestre
    hoja = get_object_or_404(HojaSemestre, pk=hoja_id)

    # Extraer nivel del nombre: "3° Semestre" -> 3
    import re
    match = re.search(r'(\d+)', hoja.nombre)
    nivel = int(match.group(1)) if match else 1

    return JsonResponse({
        'status': 'ok',
        'anio_id': hoja.anio_id,
        'anio': hoja.anio.anio,
        'nivel': nivel
    })


def api_profesores_disponibles(request):
    """
    GET /api/profesores-disponibles/
    Retorna lista de profesores para selector.
    """
    from .models import Usuarios
    profesores = Usuarios.objects.filter(rol__iexact='profesor').order_by('nombre_completo').values('id_usuario', 'nombre_completo', 'correo_electronico')

    return JsonResponse({
        'status': 'ok',
        'profesores': list(profesores)
    })


@require_POST
def api_asignar_profesor_grupo(request):
    """
    POST /api/asignar-profesor-grupo/
    Body: {grupo_asignacion, profesor_id} (profesor_id puede ser "sin_asignar")
    Actualiza TODOS los bloques del grupo (2 teoría + lab) con el mismo profesor.
    """
    import json
    from .models import AsignacionesClases, Usuarios

    try:
        data = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'status': 'error', 'message': 'JSON inválido'}, status=400)

    grupo_uuid = data.get('grupo_asignacion')
    profesor_id = data.get('profesor_id')

    if not grupo_uuid:
        return JsonResponse({'status': 'error', 'message': 'Falta grupo_asignacion'}, status=400)

    # Buscar todas las asignaciones de este grupo
    asignaciones = AsignacionesClases.objects.filter(grupo_asignacion=grupo_uuid)
    if not asignaciones.exists():
        return JsonResponse({'status': 'error', 'message': 'Grupo no encontrado'}, status=404)

    # Validar profesor si no es "sin_asignar"
    id_profesor_asignado = None
    nombre_profesor = "SIN ASIGNAR"

    if profesor_id and profesor_id != 'sin_asignar':
        try:
            profesor = Usuarios.objects.get(pk=profesor_id)
            id_profesor_asignado = profesor
            nombre_profesor = profesor.nombre_completo
        except Usuarios.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Profesor no encontrado'}, status=400)

    # Actualizar todas las asignaciones del grupo
    actualizadas = asignaciones.update(
        nombre_profesor=nombre_profesor,
        id_profesor_asignado=id_profesor_asignado
    )

    return JsonResponse({
        'status': 'ok',
        'message': f'✅ Profesor asignado a {actualizadas} bloques del grupo',
        'actualizadas': actualizadas
    })


def api_salas_teoria(request):
    """
    GET /api/salas-teoria/
    Retorna TODAS las salas (incluye laboratorios para que se vean en grupos pinned).
    """
    from .models import Salas
    salas = Salas.objects.all().order_by('nombre_sala').values(
        'id_sala', 'nombre_sala', 'tipo_sala', 'capacidad', 'id_edificio_id', 'id_edificio__id_sede_id'
    )

    return JsonResponse({
        'status': 'ok',
        'salas': list(salas)
    })


# =============================================
# CARGA DE MALLA DESDE JSON (Herramienta 2)
# =============================================

@csrf_exempt
def api_cargar_malla_json(request):
    """
    POST /api/malla/cargar-json/
    Recibe JSON completo de una malla y la carga en BD (transacción atómica).
    Reusa asignaturas existentes por código.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Solo POST permitido'})

    import json
    from django.db import transaction
    from .models import Malla, Asignatura, MallaAsignaturaSemestre, MallaRequisito, AreaAsignatura

    try:
        data = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'status': 'error', 'message': 'JSON inválido'})

    # Validar estructura mínima
    malla_info = data.get('malla')
    asignaturas = data.get('asignaturas', [])
    prerrequisitos = data.get('prerrequisitos', [])
    areas = data.get('areas', [])

    if not malla_info or not malla_info.get('codigo') or not malla_info.get('nombre'):
        return JsonResponse({'status': 'error', 'message': 'Falta malla.codigo o malla.nombre'})

    if not asignaturas:
        return JsonResponse({'status': 'error', 'message': 'No hay asignaturas en el JSON'})

    try:
        with transaction.atomic():
            # 1. Crear/actualizar Malla
            malla, created = Malla.objects.get_or_create(
                codigo=malla_info['codigo'],
                defaults={
                    'nombre': malla_info['nombre'],
                    'descripcion': malla_info.get('descripcion', ''),
                    'activo': True
                }
            )
            if not created:
                malla.nombre = malla_info['nombre']
                malla.descripcion = malla_info.get('descripcion', '')
                malla.activo = True
                malla.save()

            # 2. Sincronizar áreas (crear las que falten)
            area_map = {}  # codigo_area -> id_area
            for a in areas:
                cod = a.get('codigo')
                nom = a.get('nombre')
                if not cod or not nom:
                    continue
                area_obj, _ = AreaAsignatura.objects.get_or_create(nombre_area=nom)
                area_map[cod] = area_obj.id_area

            # 3. Procesar asignaturas: reusar por código o crear
            asig_map = {}  # codigo -> id_asignatura
            for a in asignaturas:
                cod = a.get('codigo')
                nom = a.get('nombre')
                sem = a.get('semestre')
                obl = a.get('obligatoria', True)
                area_cod = a.get('area')

                if not cod or not nom or not sem:
                    raise ValueError(f'Asignatura incompleta: {a}')

                # Buscar o crear en catálogo global
                asig_obj, _ = Asignatura.objects.get_or_create(
                    codigo=cod,
                    defaults={
                        'nombre': nom,
                        'nivel': sem,  # nivel referencial = primer semestre donde aparece
                        'id_area_id': area_map.get(area_cod)
                    }
                )
                # Actualizar nombre/area si cambió
                if asig_obj.nombre != nom:
                    asig_obj.nombre = nom
                if area_cod and asig_obj.id_area_id != area_map.get(area_cod):
                    asig_obj.id_area_id = area_map.get(area_cod)
                asig_obj.save()

                asig_map[cod] = asig_obj.id_asignatura

                # Insertar en malla_asignatura_semestre
                MallaAsignaturaSemestre.objects.update_or_create(
                    malla=malla,
                    asignatura_id=asig_obj.id_asignatura,
                    nivel=sem,
                    defaults={'obligatoria': obl}
                )

            # 4. Insertar prerrequisitos en malla_requisito
            for p in prerrequisitos:
                hija = p.get('hija')
                padre = p.get('padre')
                tipo = p.get('tipo', 'pre')
                if not hija or not padre:
                    continue
                if hija not in asig_map or padre not in asig_map:
                    raise ValueError(f'Prereq referencia código inexistente: {hija} -> {padre}')
                MallaRequisito.objects.get_or_create(
                    malla=malla,
                    asignatura_hija_id=asig_map[hija],
                    asignatura_padre_id=asig_map[padre],
                    defaults={'tipo': tipo}
                )

        return JsonResponse({
            'status': 'ok',
            'message': f'Malla {malla.codigo} cargada: {len(asignaturas)} asignaturas, {len(prerrequisitos)} prerrequisitos',
            'malla_id': malla.id_malla
        })

    except ValueError as e:
        return JsonResponse({'status': 'error', 'message': str(e)})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': f'Error interno: {str(e)}'})


def api_malla_completa(request, malla_id):
    """
    GET /api/malla/<id>/completa/
    Devuelve malla completa con asignaturas por semestre y prereqs (para editor).
    """
    from .models import Malla, MallaAsignaturaSemestre, MallaRequisito, Asignatura
    malla = Malla.objects.filter(id_malla=malla_id).first()
    if not malla:
        return JsonResponse({'status': 'error', 'message': 'Malla no encontrada'})

    # Asignaturas por semestre
    rels = MallaAsignaturaSemestre.objects.filter(malla=malla).select_related('asignatura', 'asignatura__id_area')
    asignaturas = []
    for r in rels:
        a = r.asignatura
        asignaturas.append({
            'codigo': a.codigo,
            'nombre': a.nombre,
            'area': a.id_area.nombre_area if a.id_area else '',
            'semestre': r.nivel,
            'obligatoria': r.obligatoria
        })

    # Prerrequisitos
    prereqs = MallaRequisito.objects.filter(malla=malla).select_related('asignatura_hija', 'asignatura_padre')
    prerrequisitos = []
    for p in prereqs:
        prerrequisitos.append({
            'hija': p.asignatura_hija.codigo,
            'padre': p.asignatura_padre.codigo,
            'tipo': p.tipo
        })

    # Áreas únicas
    areas = []
    seen = set()
    for a in asignaturas:
        if a['area'] and a['area'] not in seen:
            areas.append({'nombre': a['area']})
            seen.add(a['area'])

    return JsonResponse({
        'status': 'ok',
        'malla': {'codigo': malla.codigo, 'nombre': malla.nombre, 'descripcion': malla.descripcion},
        'asignaturas': asignaturas,
        'prerrequisitos': prerrequisitos,
        'areas': areas
    })


# =============================================
# VISUALIZAR / EXPORTAR MALLA (HTML + Excel/PDF)
# =============================================

def visualizar_malla(request, malla_id):
    """
    Vista HTML para ver la malla con flechas (SVG) y botones exportar.
    """
    from .models import Malla, MallaAsignaturaSemestre, MallaRequisito, Asignatura

    malla = get_object_or_404(Malla, id_malla=malla_id)

    # Asignaturas por semestre
    rels = MallaAsignaturaSemestre.objects.filter(malla=malla).select_related('asignatura', 'asignatura__id_area').order_by('nivel', 'asignatura__codigo')

    # Colores por área (fondo + texto para contraste AA)
    area_colors = {
        'Ciencias Básicas': {'bg': '#BDD7EE', 'text': '#1e3a8a'},
        'Ciencias de la Ingeniería': {'bg': '#F4B084', 'text': '#7c2d12'},
        'Especialidad Informática': {'bg': '#C6EFCE', 'text': '#4c1d95'},
        'Formación Integral': {'bg': '#FFEB9C', 'text': '#713f12'},
        'Idiomas': {'bg': '#D9E2F3', 'text': '#1e3a8a'},
        'Prácticas y Titulación': {'bg': '#E2EFDA', 'text': '#164e63'}
    }
    default_area = {'bg': '#f1f5f9', 'text': '#334155'}

    # Agrupar por semestre
    semestres = {}
    for r in rels:
        s = r.nivel
        if s not in semestres:
            semestres[s] = []
        a = r.asignatura
        area_nom = a.id_area.nombre_area if a.id_area else ''
        colors = area_colors.get(area_nom, default_area)
        semestres[s].append({
            'codigo': a.codigo,
            'nombre': a.nombre,
            'area': area_nom,
            'id': a.id_asignatura,
            'area_color': colors['bg'],
            'area_text_color': colors['text']
        })

    # Prerrequisitos
    prereqs = MallaRequisito.objects.filter(malla=malla).select_related('asignatura_hija', 'asignatura_padre')
    conexiones = []
    for p in prereqs:
        conexiones.append({
            'origen': p.asignatura_padre.codigo,
            'destino': p.asignatura_hija.codigo,
            'tipo': p.tipo
        })

    # Todos los semestres 1-10
    semestres_ordenados = {s: semestres.get(s, []) for s in range(1, 11)}

    context = {
        'malla': malla,
        'semestres': semestres_ordenados,
        'conexiones': conexiones,
        'semestres_con_datos': [s for s in range(1, 11) if semestres.get(s)],
    }
    return render(request, 'salas_app/visualizar_malla.html', context)


def exportar_malla_excel(request, malla_id):
    """
    Exporta la malla a Excel con hoja por semestre y hoja de prerrequisitos.
    """
    import openpyxl
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from django.http import HttpResponse
    from .models import Malla, MallaAsignaturaSemestre, MallaRequisito, Asignatura

    malla = get_object_or_404(Malla, id_malla=malla_id)

    wb = openpyxl.Workbook()

    # Estilos
    header_font = Font(bold=True, color='FFFFFF', size=11)
    header_fill = PatternFill(start_color='2F5496', end_color='2F5496', fill_type='solid')
    header_align = Alignment(horizontal='center', vertical='center', wrap_text=True)
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )
    area_colors = {
        'Ciencias Básicas': 'BDD7EE', 'Ciencias de la Ingeniería': 'F4B084',
        'Especialidad Informática': 'C6EFCE', 'Formación Integral': 'FFEB9C',
        'Idiomas': 'D9E2F3', 'Prácticas y Titulación': 'E2EFDA'
    }

    # Asignaturas por semestre
    rels = MallaAsignaturaSemestre.objects.filter(malla=malla).select_related('asignatura', 'asignatura__id_area').order_by('nivel', 'asignatura__codigo')

    # Hoja 1: Resumen general
    ws_resumen = wb.active
    ws_resumen.title = "Resumen"
    ws_resumen.append(['Malla', malla.codigo])
    ws_resumen.append(['Nombre', malla.nombre])
    ws_resumen.append(['Descripción', malla.descripcion or ''])
    ws_resumen.append([])
    ws_resumen.append(['Semestre', 'Código', 'Asignatura', 'Área', 'Obligatoria'])
    for cell in ws_resumen[5]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align
        cell.border = thin_border

    for r in rels:
        a = r.asignatura
        row = [r.nivel, a.codigo, a.nombre, a.id_area.nombre_area if a.id_area else '', 'Sí' if r.obligatoria else 'No']
        ws_resumen.append(row)
        for cell in ws_resumen[ws_resumen.max_row]:
            cell.border = thin_border
            cell.alignment = Alignment(vertical='center', wrap_text=True)
        # Color por área
        if a.id_area and a.id_area.nombre_area in area_colors:
            fill = PatternFill(start_color=area_colors[a.id_area.nombre_area], end_color=area_colors[a.id_area.nombre_area], fill_type='solid')
            for cell in ws_resumen[ws_resumen.max_row]:
                cell.fill = fill

    # Ajustar anchos
    ws_resumen.column_dimensions['A'].width = 12
    ws_resumen.column_dimensions['B'].width = 15
    ws_resumen.column_dimensions['C'].width = 50
    ws_resumen.column_dimensions['D'].width = 30
    ws_resumen.column_dimensions['E'].width = 12

    # Hojas por semestre
    for sem in range(1, 11):
        items = [r for r in rels if r.nivel == sem]
        if not items:
            continue
        ws = wb.create_sheet(title=f"Sem {sem}")
        ws.append(['Código', 'Asignatura', 'Área', 'Obligatoria'])
        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
            cell.border = thin_border
        for r in items:
            a = r.asignatura
            row = [a.codigo, a.nombre, a.id_area.nombre_area if a.id_area else '', 'Sí' if r.obligatoria else 'No']
            ws.append(row)
            for cell in ws[ws.max_row]:
                cell.border = thin_border
                cell.alignment = Alignment(vertical='center', wrap_text=True)
            if a.id_area and a.id_area.nombre_area in area_colors:
                fill = PatternFill(start_color=area_colors[a.id_area.nombre_area], end_color=area_colors[a.id_area.nombre_area], fill_type='solid')
                for cell in ws[ws.max_row]:
                    cell.fill = fill
        ws.column_dimensions['A'].width = 15
        ws.column_dimensions['B'].width = 55
        ws.column_dimensions['C'].width = 30
        ws.column_dimensions['D'].width = 12

    # Hoja: Prerrequisitos
    prereqs = MallaRequisito.objects.filter(malla=malla).select_related('asignatura_hija', 'asignatura_padre')
    if prereqs.exists():
        ws_pre = wb.create_sheet(title="Prerrequisitos")
        ws_pre.append(['Asignatura (Hija)', 'Requiere (Padre)', 'Tipo'])
        for cell in ws_pre[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
            cell.border = thin_border
        for p in prereqs:
            row = [p.asignatura_hija.codigo + ' - ' + p.asignatura_hija.nombre,
                   p.asignatura_padre.codigo + ' - ' + p.asignatura_padre.nombre,
                   p.tipo]
            ws_pre.append(row)
            for cell in ws_pre[ws_pre.max_row]:
                cell.border = thin_border
                cell.alignment = Alignment(vertical='center', wrap_text=True)
        ws_pre.column_dimensions['A'].width = 50
        ws_pre.column_dimensions['B'].width = 50
        ws_pre.column_dimensions['C'].width = 12

    # Hoja: Conexiones para grafo (origen, destino)
    ws_graph = wb.create_sheet(title="Grafo_Conexiones")
    ws_graph.append(['Origen', 'Destino', 'Tipo'])
    for cell in ws_graph[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align
        cell.border = thin_border
    for p in prereqs:
        ws_graph.append([p.asignatura_padre.codigo, p.asignatura_hija.codigo, p.tipo])
        for cell in ws_graph[ws_graph.max_row]:
            cell.border = thin_border

    # Respuesta
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="malla_{malla.codigo}.xlsx"'
    wb.save(response)
    return response


def exportar_malla_pdf(request, malla_id):
    """
    Exporta la malla a PDF (requiere reportlab).
    Si no está instalado, devuelve error amable.
    """
    try:
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.units import cm
        from reportlab.lib.colors import HexColor, white, black
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.enums import TA_CENTER, TA_LEFT
        from django.http import HttpResponse
        from .models import Malla, MallaAsignaturaSemestre, MallaRequisito, Asignatura
    except ImportError:
        return HttpResponse('reportlab no instalado. Ejecuta: pip install reportlab', status=500)

    malla = get_object_or_404(Malla, id_malla=malla_id)

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="malla_{malla.codigo}.pdf"'

    doc = SimpleDocTemplate(response, pagesize=landscape(A4), leftMargin=1*cm, rightMargin=1*cm, topMargin=1*cm, bottomMargin=1*cm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('CustomTitle', parent=styles['Title'], fontSize=16, spaceAfter=6, alignment=TA_CENTER)
    subtitle_style = ParagraphStyle('Subtitle', parent=styles['Normal'], fontSize=10, spaceAfter=12, alignment=TA_CENTER)
    cell_style = ParagraphStyle('Cell', parent=styles['Normal'], fontSize=7, leading=8, alignment=TA_LEFT)
    cell_center = ParagraphStyle('CellCenter', parent=cell_style, alignment=TA_CENTER)

    story = []
    story.append(Paragraph(f"Malla: {malla.codigo} - {malla.nombre}", title_style))
    story.append(Paragraph(malla.descripcion or '', subtitle_style))
    story.append(Spacer(1, 6))

    rels = MallaAsignaturaSemestre.objects.filter(malla=malla).select_related('asignatura', 'asignatura__id_area').order_by('nivel', 'asignatura__codigo')

    # Tabla general
    data = [['Sem', 'Código', 'Asignatura', 'Área', 'Obl']]
    for r in rels:
        a = r.asignatura
        data.append([
            Paragraph(str(r.nivel), cell_center),
            Paragraph(a.codigo, cell_center),
            Paragraph(a.nombre, cell_style),
            Paragraph(a.id_area.nombre_area if a.id_area else '', cell_center),
            Paragraph('Sí' if r.obligatoria else 'No', cell_center)
        ])

    # Colorear por área
    area_colors = {
        'Ciencias Básicas': HexColor('#BDD7EE'),
        'Ciencias de la Ingeniería': HexColor('#F4B084'),
        'Especialidad Informática': HexColor('#C6EFCE'),
        'Formación Integral': HexColor('#FFEB9C'),
        'Idiomas': HexColor('#D9E2F3'),
        'Prácticas y Titulación': HexColor('#E2EFDA'),
    }

    t = Table(data, colWidths=[1*cm, 2.5*cm, 9*cm, 3.5*cm, 1.2*cm])
    style_cmds = [
        ('BACKGROUND', (0,0), (-1,0), HexColor('#2F5496')),
        ('TEXTCOLOR', (0,0), (-1,0), white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('GRID', (0,0), (-1,-1), 0.5, HexColor('#CCCCCC')),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ROWHEIGHT', (0,0), (-1,-1), 14),
    ]
    # Colorear filas por área
    for i, r in enumerate(rels, 1):
        a = r.asignatura
        if a.id_area and a.id_area.nombre_area in area_colors:
            color = area_colors[a.id_area.nombre_area]
            style_cmds.append(('BACKGROUND', (0,i), (-1,i), color))

    t.setStyle(TableStyle(style_cmds))
    story.append(t)

    # Prerrequisitos
    prereqs = MallaRequisito.objects.filter(malla=malla).select_related('asignatura_hija', 'asignatura_padre')
    if prereqs.exists():
        story.append(PageBreak())
        story.append(Paragraph("Prerrequisitos", ParagraphStyle('PreTitle', parent=styles['Heading2'], fontSize=14, spaceAfter=12)))

        data_pre = [['Asignatura (Hija)', 'Requiere (Padre)', 'Tipo']]
        for p in prereqs:
            data_pre.append([
                Paragraph(f"{p.asignatura_hija.codigo} - {p.asignatura_hija.nombre}", cell_style),
                Paragraph(f"{p.asignatura_padre.codigo} - {p.asignatura_padre.nombre}", cell_style),
                Paragraph(p.tipo, cell_center)
            ])

        t2 = Table(data_pre, colWidths=[8*cm, 8*cm, 2*cm])
        t2.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), HexColor('#2F5496')),
            ('TEXTCOLOR', (0,0), (-1,0), white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,-1), 7),
            ('GRID', (0,0), (-1,-1), 0.5, HexColor('#CCCCCC')),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(t2)

    doc.build(story)
    return response


def lista_mallas_visual(request):
    """
    Lista todas las mallas con botones para visualizar/exportar.
    """
    from django.db.models import Count
    from .models import Malla, MallaAsignaturaSemestre, MallaRequisito
    mallas = Malla.objects.filter(activo=True).order_by('codigo').annotate(
        asignaturas_count=Count('mallaasignaturasemestre', distinct=True),
        prereqs_count=Count('mallarequisito', distinct=True)
    )
    return render(request, 'salas_app/lista_mallas_visual.html', {'mallas': mallas})