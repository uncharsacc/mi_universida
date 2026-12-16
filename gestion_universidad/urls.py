"""
URL configuration for gestion_universidad project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from salas_app import views


urlpatterns = [
    path('', views.login_view, name='login'),
    path('menu/', views.menu_principal, name='menu_principal'),
    path('horario/', views.home, name='home'),

    # ASISTENTE UNIFICADO (1 POST atómico - reemplaza asistente_rapido + confirmar_asistente)
    path('asistente/', views.asistente_unificado, name='asistente_unificado'),

    # RESERVAS
    path('reservar/', views.crear_reserva, name='crear_reserva'),
    path('reservar-admin/', views.crear_reserva_administrativa, name='crear_reserva_admin'),
    path('eliminar/<int:id_reserva>/', views.eliminar_reserva, name='eliminar_reserva'),
    path('editar-reserva/<int:id_reserva>/', views.editar_reserva, name='editar_reserva'),
    path('horario/mover-asignacion/', views.mover_asignacion, name='mover_asignacion'),

    # GESTIÓN AÑO/SEMESTRE UNIFICADA (reemplaza crear-anio + crear-semestre)
    path('gestionar-anio-semestre/', views.gestionar_anio_semestre, name='gestionar_anio_semestre'),
    path('eliminar-anio/<int:anio_id>/', views.eliminar_anio_academico, name='eliminar_anio_academico'),
    path('eliminar-hoja/', views.eliminar_hoja_completa, name='eliminar_hoja'),

    # DISPONIBILIDAD
    path('guardar-disponibilidad/', views.guardar_disponibilidad, name='guardar_disponibilidad'),
    path('obtener-disponibilidad-profe/<int:profesor_id>/', views.obtener_disponibilidad_profe, name='obtener_disponibilidad_profe'),

    # GENERADOR RÁPIDO (Solo Admin)
    path('generador-rapido/', views.generador_rapido, name='generador_rapido'),
    path('api/asignaturas-malla/', views.api_asignaturas_malla, name='api_asignaturas_malla'),

    # CARGA DE MALLA (Herramientas HTML)
    path('cargador-malla/', views.cargador_malla, name='cargador_malla'),
    path('api/malla/cargar-json/', views.api_cargar_malla_json, name='api_cargar_malla_json'),
    path('api/malla/<int:malla_id>/completa/', views.api_malla_completa, name='api_malla_completa'),

    # VISUALIZAR / EXPORTAR MALLA
    path('mallas/', views.lista_mallas_visual, name='lista_mallas_visual'),
    path('malla/<int:malla_id>/', views.visualizar_malla, name='visualizar_malla'),
    path('malla/<int:malla_id>/excel/', views.exportar_malla_excel, name='exportar_malla_excel'),
    path('malla/<int:malla_id>/pdf/', views.exportar_malla_pdf, name='exportar_malla_pdf'),

    # ASIGNACIÓN INTELIGENTE (Admin)
    path('asignacion-inteligente/', views.crear_asignacion_inteligente, name='crear_asignacion_inteligente'),
    path('api/asignaturas-malla-nivel/', views.api_asignaturas_malla_nivel, name='api_asignaturas_malla_nivel'),
    path('api/validar-disponibilidad/', views.api_validar_disponibilidad, name='api_validar_disponibilidad'),
    path('api/hoja-info/', views.api_hoja_info, name='api_hoja_info'),
    path('api/profesores-disponibles/', views.api_profesores_disponibles, name='api_profesores_disponibles'),
    path('api/salas-teoria/', views.api_salas_teoria, name='api_salas_teoria'),
    path('api/asignar-profesor-grupo/', views.api_asignar_profesor_grupo, name='api_asignar_profesor_grupo'),
    path('api/lab-preview/', views.api_lab_preview, name='api_lab_preview'),

    # OTROS
    path('asignaciones/', views.ver_asignaciones, name='ver_asignaciones'),
    path('cambiar-anio/<int:anio_id>/', views.cambiar_anio_activo, name='cambiar_anio'),
    path('fijar-anio/', views.fijar_anio, name='fijar_anio'),
]