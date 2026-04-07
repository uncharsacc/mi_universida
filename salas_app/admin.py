from django.contrib import admin
from .models import (
    Sedes, Edificios, Salas, BloquesHorarios,
    Usuarios, AsignacionesClases, AnioAcademico
)

admin.site.register(Sedes)
admin.site.register(Edificios)
admin.site.register(Salas)
admin.site.register(BloquesHorarios)
admin.site.register(Usuarios)
admin.site.register(AsignacionesClases)

@admin.register(AnioAcademico)
class AnioAcademicoAdmin(admin.ModelAdmin):
    list_display = ("anio", "activo")
    actions = ["hacer_activo"]

    def hacer_activo(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(request, "Selecciona solo un año ❌")
            return

        AnioAcademico.objects.update(activo=False)
        queryset.update(activo=True)

        self.message_user(request, "Año activado correctamente ✅")