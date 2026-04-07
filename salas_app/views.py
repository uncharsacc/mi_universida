from django.shortcuts import render, redirect, get_object_or_404
from .models import Usuarios, BloquesHorarios, Salas, AsignacionesClases, Sedes, Edificios, AnioAcademico, HojaSemestre,DisponibilidadDocente
from django.db import IntegrityError
from django.contrib import messages
from django.http import JsonResponse
import json
from django.db.models import Q
import random
from datetime import datetime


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
    if rol == 'administrador' or rol == 'administrativo':
        # El jefe puede navegar temporalmente con la URL ?anio_id=
        anio_id_url = request.GET.get("anio_id")
        if anio_id_url:
            anio_obj = AnioAcademico.objects.filter(id=anio_id_url).first()
        else:
            anio_obj = anio_con_pin
    else:
        # PROFESORES Y JUAN 2: No eligen, ven el que tú dejaste con el PIN en la BD
        anio_obj = anio_con_pin

    # Fallback de seguridad
    if not anio_obj:
        anio_obj = anio_con_pin

    # Buscamos los semestres del año que quedó seleccionado
    lista_semestres = HojaSemestre.objects.filter(anio=anio_obj).order_by('nombre')

    if rol == 'administrador' or rol == 'administrativo':
        hoja_id = request.GET.get('hoja_id')
        if hoja_id:
            hoja_actual = HojaSemestre.objects.filter(id=hoja_id).first()
        else:
            hoja_actual = lista_semestres.first()
    else:
        hoja_actual = lista_semestres.first()

    # --- 2. FILTRADO DE CLASES (RAMOS) ---
    bloques = BloquesHorarios.objects.all().order_by('hora_inicio')
    salas = Salas.objects.all().select_related('id_edificio')
    casas = Sedes.objects.all()

    if rol == 'administrador' or rol == 'administrativo':
        if hoja_actual:
            reservas = AsignacionesClases.objects.filter(hoja=hoja_actual).select_related('id_sala')
        else:
            reservas = []
    else:
        # Profesores y Juan 2 ven sus propios ramos de ESE año
        if hoja_actual:
            reservas = AsignacionesClases.objects.filter(nombre_profesor=nombre_usuario, hoja__anio=anio_obj).select_related('id_sala')
        else:
            reservas = []

    # --- 3. CARGAR DISPONIBILIDAD ---
    mis_disponibilidades = []
    if usuario_id:
        from .models import DisponibilidadDocente
        dispo_queryset = DisponibilidadDocente.objects.filter(
            id_usuario_id=usuario_id,
            id_anio=anio_obj 
        )
        mis_disponibilidades = [f"{d.id_bloque_id},{d.dia_semana}" for d in dispo_queryset]

    # --- 4. COLORES Y DICCIONARIOS ---
    for res in reservas:
        if not res.color_hex or res.color_hex == "#0d6efd":
            hash_color = hash(res.nombre_curso)
            r = (hash_color & 0xFF0000) >> 16
            g = (hash_color & 0x00FF00) >> 8
            b = hash_color & 0x0000FF
            res.color_hex = f'#{r:02x}{g:02x}{b:02x}'

    edificios_dict = {}
    for c in casas:
        edif_list = list(Edificios.objects.filter(id_sede=c.id_sede).values('id_edificio', 'nombre_edificio'))
        edificios_dict[str(c.id_sede)] = edif_list 

    from django.db.models import Q
    profesores_all = Usuarios.objects.filter(
            Q(rol__icontains='profesor') | Q(rol__iexact='admin')
        ).exclude(rol__iexact='administrador')

    return render(request, 'salas_app/index.html', {
        'bloques': bloques,
        'salas': salas,
        'casas': casas,
        'edificios_json': json.dumps(edificios_dict),
        'nombre': nombre_usuario,
        'reservas': reservas,
        'rol': rol,
        'lista_anios': lista_anios,
        'anio_actual_obj': anio_obj, # Ahora este siempre tiene el objeto año
        'lista_semestres': lista_semestres,
        'hoja_actual_obj': hoja_actual,
        'profesores_all': profesores_all,
        'mis_disponibilidades': mis_disponibilidades,
        'es_vista_admin': False 
    })

# --- CREAR RESERVA (MANUAL PROFESOR) ---
def crear_reserva(request):
    if request.method == 'POST':
        # 1. Capturamos la ID de la hoja desde el formulario (la pasaremos desde el HTML)
        hoja_id = request.POST.get('hoja_id')
        sala_id = request.POST.get('sala_id')
        bloque_id = request.POST.get('bloque_id')
        dia = request.POST.get('dia_nombre')
        curso = request.POST.get('nombre_curso')
        profesor = request.session.get('usuario_nombre')

        # Buscamos el objeto HojaSemestre real
        hoja_obj = HojaSemestre.objects.filter(id=hoja_id).first()

        # (Mantengo tu lógica de choque de profesor)
        choque_profesor = AsignacionesClases.objects.filter(
            nombre_profesor=profesor,
            id_bloque_id=bloque_id,
            dia_semana=dia,
            hoja=hoja_obj # Filtramos el choque solo en este semestre
        ).exists()

        if choque_profesor:
            messages.error(request, f"⚠️ ¡Conflicto de Horario! El profesor ya tiene otra clase asignada el {dia} en este mismo bloque.")
            return redirect('home')

        try:
            # GUARDADO CORREGIDO: Usamos el campo 'hoja'
            AsignacionesClases.objects.create(
                id_sala_id=sala_id,
                id_bloque_id=bloque_id,
                dia_semana=dia,
                nombre_curso=curso,
                nombre_profesor=profesor,
                hoja=hoja_obj # <--- CONEXIÓN A POSTGRES
            )
            return redirect('home')
        except Exception as e:
            print(f"Error: {e}")
            messages.error(request, "Error al crear la reserva.")
            
    return redirect('home')

# --- CREAR RESERVA (administrador GLOBAL) ---
def crear_reserva_administrativa(request):
    rol = str(request.session.get('usuario_rol', '')).lower()
    
    if request.method == 'POST' and (rol == 'administrador' or rol == 'administrativo'):
        id_profe = request.POST.get('id_profesor')
        dia = request.POST.get('dia_nombre')
        bloque_id = request.POST.get('bloque_id')
        hoja_id = request.POST.get('hoja_id')
        
        # Obtenemos la hoja para saber a qué año pertenece la asignación
        hoja_obj = HojaSemestre.objects.filter(id=hoja_id).first()
        if not hoja_obj:
            messages.error(request, "Error: No se encontró la hoja de destino.")
            return redirect('home')

        # --- NUEVA VALIDACIÓN: CHOQUE DE HORARIO DEL PROFESOR ---
        # Verificamos si el profesor ya tiene OTRA clase en el mismo bloque/día dentro del mismo AÑO
        choque_profe = AsignacionesClases.objects.filter(
            id_profesor_asignado_id=id_profe,
            dia_semana=dia,
            id_bloque_id=bloque_id,
            hoja__anio=hoja_obj.anio # Validamos contra todo el año escolar
        ).exists()

        if choque_profe:
            messages.error(request, f"¡Atención! El profesor seleccionado ya tiene una clase asignada el {dia} en este bloque.")
            return redirect('home')

        # --- VALIDACIÓN DE DISPONIBILIDAD (Tu lógica existente) ---
        from .models import DisponibilidadDocente
        esta_disponible = DisponibilidadDocente.objects.filter(
            id_usuario_id=id_profe,
            dia_semana=dia,
            id_bloque_id=bloque_id,
            id_anio=hoja_obj.anio
        ).exists()

        if not esta_disponible:
            messages.error(request, f"¡Error! El profesor no tiene marcado el {dia} en este bloque como disponible.")
            return redirect('home')

        # --- SI TODO ESTÁ OK, GUARDAMOS ---
        try:
            profesor_obj = Usuarios.objects.get(id_usuario=id_profe)
            AsignacionesClases.objects.create(
                id_sala_id=request.POST.get('sala_id'),
                id_bloque_id=bloque_id,
                dia_semana=dia,
                nombre_curso=request.POST.get('nombre_curso'),
                id_profesor_asignado=profesor_obj,
                nombre_profesor=profesor_obj.nombre_completo,
                hoja=hoja_obj,
                color_hex=request.POST.get('color_curso', '#0d6efd')
            )
            messages.success(request, "Clase asignada correctamente.")
        except Exception as e:
            print(f"Error: {e}")
            messages.error(request, "Ocurrió un error inesperado al guardar.")
            
    return redirect('home')

# --- ELIMINAR RESERVA ---
def eliminar_reserva(request, id_reserva):
    reserva = get_object_or_404(AsignacionesClases, id_asignacion=id_reserva)
    rol = str(request.session.get('usuario_rol', '')).lower()
    nombre_actual = request.session.get('usuario_nombre')

    # EL CAMBIO: Si soy administrador O administrativo, puedo borrar CUALQUIER cosa
    if rol == 'administrador' or rol == 'administrativo' or reserva.nombre_profesor == nombre_actual:
        reserva.delete()
        messages.success(request, "Clase eliminada correctamente.")
    else:
        messages.error(request, "No tienes permiso para borrar esta clase.")
        
    return redirect('home')
# --- MENÚ PRINCIPAL ---
def menu_principal(request):
    if 'usuario_id' not in request.session:
        return redirect('login')

    # 1. Obtenemos el rol en minúsculas
    rol_actual = str(request.session.get('usuario_rol', '')).lower()
    nombre_usuario = request.session.get('usuario_nombre')

    # 2. Definimos quién NO debe ver el asistente (los roles que mencionaste)
    # Si el rol es 'profesor', 'admin' o 'administrador', mostrar_asistente será False
    roles_bloqueados = ['profesor', 'admin']
    
    mostrar_asistente = True
    if rol_actual in roles_bloqueados:
        mostrar_asistente = False

    # 3. Traemos los profes para el modal si es un rol administrativo
    es_autorizado = (rol_actual in ['admin', 'administrador', 'administrativo'])
    profesores = []
    if es_autorizado:
        profesores = Usuarios.objects.filter(rol__icontains='profesor')

    return render(request, 'salas_app/menu_principal.html', { 
        'nombre': nombre_usuario,
        'es_admin': es_autorizado,
        'es_administrador': (rol_actual == 'administrador'),
        'profesores': profesores,
        'mostrar_asistente': mostrar_asistente # <-- Este es el interruptor
    })

# --- ASISTENTE INTELIGENTE ---
# --- 1. BUSCADOR DE DISPONIBILIDAD ---
def asistente_rapido(request):
    if request.method == 'POST':
        curso = request.POST.get('nombre_curso', '').strip()
        if not curso:
            return JsonResponse({'status': 'error', 'message': 'El nombre de la asignatura es obligatorio.'})

        # --- LÓGICA DE HOJA FLEXIBLE ---
        # Si viene una ID la usamos, si no, buscamos la primera que exista en la BD para que no de error.
        hoja_id = request.POST.get('hoja_id')
        if hoja_id and hoja_id != "":
            hoja_obj = HojaSemestre.objects.filter(id=hoja_id).first()
        else:
            hoja_obj = HojaSemestre.objects.first() 
        
        # Si la BD está vacía de hojas, no podemos seguir
        if not hoja_obj:
            return JsonResponse({'status': 'error', 'message': 'No hay semestres creados en el sistema.'})

        cant_bloques = int(request.POST.get('cant_bloques', 1))
        necesita_lab = request.POST.get('check_lab') == 'on'
        profesor = request.session.get('usuario_nombre')
        
        dias = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes','Sabado']
        bloques_lista = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
        
        salas_teoria = Salas.objects.exclude(tipo_sala__icontains='Laboratorio')
        salas_lab = Salas.objects.filter(tipo_sala__icontains='Laboratorio')

        asignado_teoria = False
        intentos_t = 0
        sugerencia = {}

        while not asignado_teoria and intentos_t < 100:
            intentos_t += 1
            dia_t = random.choice(dias)
            sala_t = random.choice(salas_teoria)
            
            max_idx = len(bloques_lista) - cant_bloques
            if max_idx < 0: continue
            
            idx_inicio = random.randint(0, max_idx)
            bloques_candidatos = bloques_lista[idx_inicio : idx_inicio + cant_bloques]

            # --- CAMBIO IMPORTANTE ---
            # Quitamos el filtro 'hoja=hoja_obj' para que busque disponibilidad REAL 
            # en todas las clases existentes (para que no choquen salas ni profes).
            choque = AsignacionesClases.objects.filter(
                dia_semana=dia_t, 
                id_sala=sala_t, 
                id_bloque__in=bloques_candidatos
            ).exists() or AsignacionesClases.objects.filter(
                dia_semana=dia_t, 
                nombre_profesor=profesor, 
                id_bloque__in=bloques_candidatos
            ).exists()

            if not choque:
                sugerencia = {
                    'curso': curso,
                    'dia_t': dia_t,
                    'sala_t_id': sala_t.id_sala,
                    'sala_t_nom': sala_t.nombre_sala,
                    'cant_t': cant_bloques,
                    'bloques_ids': [b.id_bloque for b in bloques_candidatos],
                    'horas_txt': [b.hora_inicio.strftime('%H:%M') for b in bloques_candidatos],
                    'hoja_id': hoja_obj.id # Guardamos la ID para el paso final
                }
                idx_ref = idx_inicio
                asignado_teoria = True

        if necesita_lab and asignado_teoria:
            asignado_lab = False
            intentos_l = 0
            while not asignado_lab and intentos_l < 100:
                intentos_l += 1
                dia_l = random.choice(dias)
                bloque_l = random.choice(bloques_lista)
                idx_bl = bloques_lista.index(bloque_l)
                sala_l = random.choice(salas_lab)

                if dia_l == sugerencia['dia_t']:
                    vecinos = list(range(idx_ref - 1, idx_ref + cant_bloques + 1))
                    if idx_bl in vecinos: continue

                # También buscamos choque global para el Laboratorio
                choque_l = AsignacionesClases.objects.filter(
                    dia_semana=dia_l, id_sala=sala_l, id_bloque=bloque_l
                ).exists() or AsignacionesClases.objects.filter(
                    dia_semana=dia_l, nombre_profesor=profesor, id_bloque=bloque_l
                ).exists()

                if not choque_l:
                    sugerencia.update({
                        'dia_l': dia_l, 'bl_id': bloque_l.id_bloque,
                        'sala_l_id': sala_l.id_sala, 'sala_l_nom': sala_l.nombre_sala,
                        'hora_l': bloque_l.hora_inicio.strftime('%H:%M')
                    })
                    asignado_lab = True

        if asignado_teoria:
            request.session['sugerencia_temp'] = sugerencia
            return JsonResponse({'status': 'ok', 'sugerencia': sugerencia})
        
        return JsonResponse({'status': 'error', 'message': 'No se hallaron cupos libres en ninguna sala.'})

    return redirect('menu_principal')

# --- CONFIRMAR ASISTENTE ---
# --- 2. CONFIRMAR Y GUARDAR EN LA HOJA ---
def confirmar_asistente(request):
    sugerencia = request.session.get('sugerencia_temp')
    profesor = request.session.get('usuario_nombre')
    
    # Buscamos la hoja: primero de la URL, si no, de la sugerencia guardada
    hoja_id = request.GET.get('hoja_id') or (sugerencia.get('hoja_id') if sugerencia else None)
    hoja_obj = HojaSemestre.objects.filter(id=hoja_id).first()

    if sugerencia and hoja_obj:
        # Guardamos Teoría
        for b_id in sugerencia['bloques_ids']:
            AsignacionesClases.objects.create(
                id_sala_id=sugerencia['sala_t_id'],
                id_bloque_id=b_id,
                dia_semana=sugerencia['dia_t'],
                nombre_curso=sugerencia['curso'],
                nombre_profesor=profesor,
                hoja=hoja_obj  # <--- Esto lo guarda en la hoja correcta
            )
        # Guardamos Lab
        if 'dia_l' in sugerencia:
            AsignacionesClases.objects.create(
                id_sala_id=sugerencia['sala_l_id'],
                id_bloque_id=sugerencia['bl_id'],
                dia_semana=sugerencia['dia_l'],
                nombre_curso=f"{sugerencia['curso']} (LAB)",
                nombre_profesor=profesor,
                hoja=hoja_obj
            )
        del request.session['sugerencia_temp']
        messages.success(request, f"Ramo '{sugerencia['curso']}' agendado con éxito.")
        return redirect(f"/horario/?hoja_id={hoja_id}") # Volvemos directo al semestre
    
    return redirect('menu_principal')

# --- VER HORARIO PROFESOR (ADMIN) ---
def ver_horario_profe(request, id_profe):
    profesor = get_object_or_404(Usuarios, id_usuario=id_profe)
    bloques = BloquesHorarios.objects.all().order_by('hora_inicio')
    nombre_busqueda = profesor.nombre_completo.strip()
    
    reservas = AsignacionesClases.objects.filter(
        nombre_profesor__iexact=nombre_busqueda
    ).select_related('id_sala','hoja')
    
    return render(request, 'salas_app/index.html', {
        'bloques': bloques,
        'nombre': nombre_busqueda,
        'reservas': reservas,
        'es_vista_admin': True,
        'salas': Salas.objects.all(),
        'casas': Sedes.objects.all(),
        'edificios_json': json.dumps({})
    })
def eliminar_hoja_completa(request):
    if request.method == 'POST':
        # 1. Recibimos la ID del semestre desde el formulario
        hoja_id = request.POST.get('nombre_hoja') 
        
        if hoja_id:
            # 2. Primero borramos el Semestre de la tabla HojaSemestre
            # Como pusimos "ON DELETE CASCADE" en Postgres, 
            # ¡esto borrará automáticamente todas las clases de ese semestre!
            from .models import HojaSemestre
            HojaSemestre.objects.filter(id=hoja_id).delete()
            
    return redirect('home')

def crear_anio_academico(request):
    if request.method == 'POST':
        rol = str(request.session.get('usuario_rol', '')).lower()
        
        # Solo el admin puede crear años
        if rol == 'administrador' or rol == 'administrativo':
            nuevo_anio_valor = request.POST.get('nuevo_anio')
            
            if nuevo_anio_valor and nuevo_anio_valor.isdigit():
                anio_entero = int(nuevo_anio_valor)
                
                # 1. Verificamos que no exista ya ese año
                if not AnioAcademico.objects.filter(anio=anio_entero).exists():
                    # 2. Creamos el Año Académico
                    anio_base = request.POST.get('nuevo_anio')

                    anio_1 = f"{anio_base}-1"
                    anio_2 = f"{anio_base}-2"

                    # Crear primer "año-semestre"
                    if not AnioAcademico.objects.filter(anio=anio_1).exists():
                        AnioAcademico.objects.create(anio=anio_1)

                    # Crear segundo "año-semestre"
                    if not AnioAcademico.objects.filter(anio=anio_2).exists():
                        AnioAcademico.objects.create(anio=anio_2)
                    
                    # 3. CREACIÓN AUTOMÁTICA DE SEMESTRES (Aquí está la magia)
                    # Creamos el primer semestre
                    
                    
                    messages.success(request, f"Año {anio_entero} creado con sus 2 semestres automáticamente.")
                else:
                    messages.error(request, f"El año {anio_entero} ya existe.")
            else:
                messages.error(request, "El valor del año no es válido.")
                
    return redirect('home')
def crear_nuevo_semestre(request):
    if request.method == 'POST':
        rol = str(request.session.get('usuario_rol', '')).lower()
        
        if rol == 'administrador' or rol == 'administrativo':
            anio_id = request.POST.get('anio_id_para_semestre')
            nombre_semestre = request.POST.get('nombre_semestre_nuevo') # Ej: "1° Semestre"

            if anio_id and nombre_semestre:
                anio_obj = AnioAcademico.objects.get(id=anio_id)
                # Creamos el registro en PostgreSQL
                HojaSemestre.objects.create(nombre=nombre_semestre, anio=anio_obj)
                messages.success(request, f"'{nombre_semestre}' creado en el año {anio_obj.anio}.")
            else:
                messages.error(request, "Faltan datos para crear el semestre.")
                
    return redirect('home') # Volvemos a la pantalla principal
def editar_reserva(request, id_reserva):
    if request.method == 'POST':
        # Buscamos la clase en la base de datos
        reserva = get_object_or_404(AsignacionesClases, id_asignacion=id_reserva)
        
        # Sacamos los datos nuevos del formulario
        nuevo_nombre_curso = request.POST.get('nombre_curso')
        id_nuevo_profe = request.POST.get('id_profesor')
        
        # Buscamos al profe nuevo
        profe_obj = get_object_or_404(Usuarios, id_usuario=id_nuevo_profe)
        
        # Guardamos los cambios en PostgreSQL
        reserva.nombre_curso = nuevo_nombre_curso
        reserva.id_profesor_asignado = profe_obj
        reserva.nombre_profesor = profe_obj.nombre_completo # Actualizamos el nombre texto también
        reserva.save()
        
        messages.success(request, "¡Clase actualizada correctamente!")
        
    return redirect('home')

def guardar_disponibilidad(request):
    if request.method == 'POST':
        usuario_id = request.session.get('usuario_id')
        dia = request.POST.get('dia')
        bloque_id = request.POST.get('bloque_id')
        anio_id = request.POST.get('anio_id') 

        from .models import DisponibilidadDocente
        
        # Intentamos obtenerlo incluyendo el AÑO en la búsqueda
        # Si no existe para ese año, lo creará sin chocar con otros años
        dispo, created = DisponibilidadDocente.objects.get_or_create(
            id_usuario_id=usuario_id,
            dia_semana=dia,
            id_bloque_id=bloque_id,
            id_anio_id=anio_id  # <--- Fundamental
        )
        
        if not created:
            dispo.delete()
            return JsonResponse({'status': 'ok', 'accion': 'borrado'})
        
        return JsonResponse({'status': 'ok', 'accion': 'creado'})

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