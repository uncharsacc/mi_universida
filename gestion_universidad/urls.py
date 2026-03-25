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
from salas_app.views import home, login_view
from salas_app import views  # <--- ESTA ES LA LÍNEA QUE TE FALTA

urlpatterns = [
    
    path('', views.login_view, name='login'),

    path('menu/', views.menu_principal, name='menu_principal'), # <-- Debe llamarse as
    path('horario/', views.home, name='home'),
    path('asistente/', views.asistente_rapido, name='asistente_rapido'), # <-- Para el botón verde
    path('horario/profesor/<int:id_profe>/', views.ver_horario_profe, name='ver_horario_profe'),
    path('reservar/', views.crear_reserva, name='crear_reserva'),
    path('eliminar/<int:id_reserva>/', views.eliminar_reserva, name='eliminar_reserva'), # NUEVA
]