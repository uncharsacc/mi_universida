from django.contrib import admin
from .models import Sedes, Edificios, Salas, BloquesHorarios, Usuarios, AsignacionesClases

admin.site.register(Sedes)
admin.site.register(Edificios)
admin.site.register(Salas)
admin.site.register(BloquesHorarios)
admin.site.register(Usuarios)
admin.site.register(AsignacionesClases)