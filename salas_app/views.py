from django.shortcuts import render, redirect, get_object_or_404
from .models import Usuarios, BloquesHorarios, Salas, AsignacionesClases, Sedes, Edificios
from django.db import IntegrityError
from django.contrib import messages
import json

def login_view(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        clave = request.POST.get('password', '').strip()
        
        # Aquí definiste la variable como "user"
        user = Usuarios.objects.filter(
            correo_electronico__iexact=email, 
            contrasena=clave
        ).first()
        
        if user:
            request.session['usuario_id'] = user.id_usuario
            request.session['usuario_nombre'] = user.nombre_completo
            request.session['usuario_email'] = user.correo_electronico
            
            # CORRECCIÓN: Debe ser user.rol (con 'user', no 'usuario')
            request.session['usuario_rol'] = user.rol
            
            # CAMBIO: Ahora mandamos al menú, no al horario directo
            return redirect('menu_principal') 
        else:
            return render(request, 'salas_app/login.html', {
                'error': 'Correo o contraseña incorrectos.'
            })
            
    return render(request, 'salas_app/login.html')

def home(request):
    if 'usuario_id' not in request.session:
        return redirect('login')

    # 1. Traemos los datos básicos
    bloques = BloquesHorarios.objects.all().order_by('hora_inicio')

    salas = Salas.objects.all().select_related('id_edificio__id_sede')

    reservas = AsignacionesClases.objects.all().select_related('id_sala')
    
    # 2. Traemos las CASAS para el primer select del modal
    casas = Sedes.objects.all()

    # 3. Creamos un diccionario de EDIFICIOS agrupados por casa para el JavaScript
    edificios_dict = {}

    for c in casas:
        # Usamos el ID de la sede que vemos en tu pgAdmin (el 1 de Casa Central)
        lista_edificios = list(Edificios.objects.filter(id_sede=c.id_sede).values('id_edificio', 'nombre_edificio'))
        edificios_dict[str(c.id_sede)] = lista_edificios # Lo guardamos como string para el JS
    
    # 4. Pasamos todo al HTML
    return render(request, 'salas_app/index.html', {
        'bloques': bloques,
        'salas': salas,
        'casas': casas, # <-- Esto llena el select de Casas
        'edificios_json': json.dumps(edificios_dict), # <-- Esto le da la data al JS
        'nombre': request.session.get('usuario_nombre'),
        'reservas': reservas
    })

def crear_reserva(request):
    if request.method == 'POST':
        sala_id = request.POST.get('sala_id')
        bloque_id = request.POST.get('bloque_id')
        dia = request.POST.get('dia_nombre')
        curso = request.POST.get('nombre_curso')
        profesor = request.session.get('usuario_nombre')

        # RESTRICCIÓN: ¿El profesor ya tiene una sala en este mismo bloque y día?
        choque_profesor = AsignacionesClases.objects.filter(
            nombre_profesor=profesor,
            id_bloque_id=bloque_id,
            dia_semana=dia
        ).exists()

        if choque_profesor:
            return render(request, 'salas_app/index.html', {
                'error_choque': f"¡Error! Tú ya tienes una clase asignada en este bloque ({dia}).",
                'bloques': BloquesHorarios.objects.all().order_by('hora_inicio'),
                'salas': Salas.objects.all(),
                'reservas': AsignacionesClases.objects.all().select_related('id_sala'),
                'nombre': profesor
            })

        try:
            AsignacionesClases.objects.create(
                id_sala_id=sala_id,
                id_bloque_id=bloque_id,
                dia_semana=dia,
                nombre_curso=curso,
                nombre_profesor=profesor
            )
            return redirect('home')
        except IntegrityError:
            return render(request, 'salas_app/index.html', {
                'error_choque': "¡Error! Esta sala ya fue ocupada por otro profesor en este horario.",
                'bloques': BloquesHorarios.objects.all().order_by('hora_inicio'),
                'salas': Salas.objects.all(),
                'reservas': AsignacionesClases.objects.all().select_related('id_sala'),
                'nombre': profesor
            })
    return redirect('home')

def eliminar_reserva(request, id_reserva):
    reserva = get_object_or_404(AsignacionesClases, id_asignacion=id_reserva)
    
    # REGLA DE ORO: Solo el dueño borra
    if reserva.nombre_profesor == request.session.get('usuario_nombre'):
        reserva.delete()
    
    return redirect('home')

def menu_principal(request):
    if 'usuario_id' not in request.session:
        return redirect('login')

    rol_actual = request.session.get('usuario_rol') 
    
    # Esto ahora sí funcionará porque corregimos el login arriba
    es_admin = (rol_actual == 'Admin') 

    profesores = []
    if es_admin:
        # Nota: Ya importaste Usuarios arriba, no necesitas el 'from .models' aquí adentro
        profesores = Usuarios.objects.filter(rol='profesor')

    # CAMBIO: Apuntamos al nuevo archivo del menú
    return render(request, 'salas_app/menu_principal.html', { 
        'nombre': request.session.get('usuario_nombre'),
        'es_admin': es_admin,
        'profesores': profesores
    })
def asistente_rapido(request):
    if request.method == 'POST':
        # Aquí recibimos lo que el profe puso en el asistente
        curso = request.POST.get('nombre_curso')
        bloques = int(request.POST.get('cant_bloques')) # 1, 2 o 3
        necesita_lab = request.POST.get('check_lab') == 'on'
        
        # Lógica simple: Buscamos el primer bloque libre del Lunes
        # (Después podemos hacerlo más inteligente)
        from .models import BloquesHorarios, Salas, AsignacionesClases
        
        bloque_libre = BloquesHorarios.objects.first() # El de las 08:30
        sala_sugerida = Salas.objects.filter(tipo_sala__icontains='Laboratorio' if necesita_lab else 'Normal').first()
        
        if bloque_libre and sala_sugerida:
            AsignacionesClases.objects.create(
                id_sala=sala_sugerida,
                id_bloque=bloque_libre,
                dia_semana='Lunes',
                nombre_curso=curso,
                nombre_profesor=request.session.get('usuario_nombre')
            )
            return redirect('home') # Te manda al horario para que veas tu clase
            
    return redirect('menu_principal')
def ver_horario_profe(request, id_profe):
    profesor = get_object_or_404(Usuarios, id_usuario=id_profe)
    # Aquí reutilizamos la lógica del home pero solo para este profesor
    bloques = BloquesHorarios.objects.all().order_by('hora_inicio')
    # Filtramos las reservas por el nombre del profesor seleccionado
    reservas = AsignacionesClases.objects.filter(nombre_profesor=profesor.nombre_completo)
    
    return render(request, 'salas_app/index.html', {
        'bloques': bloques,
        'nombre': f"Horario de: {profesor.nombre_completo}",
        'reservas': reservas,
        'es_vista_admin': True # Para ocultar botones de reserva si quieres
    })