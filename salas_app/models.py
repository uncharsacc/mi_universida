from django.db import models

# 1. SEDES (Lo que antes llamamos Casas)
class Sedes(models.Model):
    id_sede = models.AutoField(primary_key=True)
    nombre_sede = models.CharField(max_length=100)

    class Meta:
        managed = False
        db_table = 'Sedes' # Asegúrate que esté igual a pgAdmin

# 2. EDIFICIOS (Conectado a Sedes)
class Edificios(models.Model):
    id_edificio = models.AutoField(primary_key=True)
    # Cambia id_sede_id si es necesario, pero id_sede suele funcionar
    id_sede = models.ForeignKey(Sedes, on_delete=models.DO_NOTHING, db_column='id_sede')
    nombre_edificio = models.CharField(max_length=100)

    class Meta:
        managed = False
        db_table = 'Edificios' # Con E mayúscula como en tu lista de tablas

# 3. SALAS (Conectado a Edificios)
class Salas(models.Model):
    id_sala = models.AutoField(primary_key=True)
    id_edificio = models.ForeignKey(Edificios, on_delete=models.CASCADE, db_column='id_edificio')
    piso = models.IntegerField()
    nombre_sala = models.CharField(max_length=20)
    tipo_sala = models.CharField(max_length=50, db_column='tipo_sala') # Nombre exacto de tu pgAdmin
    capacidad = models.IntegerField()
    descripcion = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'Salas'

# 4. BLOQUES HORARIOS
class BloquesHorarios(models.Model):
    id_bloque = models.AutoField(primary_key=True)
    etiqueta = models.CharField(max_length=20)
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()

    class Meta:
        managed = False
        db_table = 'BloquesHorarios'

# 5. USUARIOS
class Usuarios(models.Model):
    id_usuario = models.AutoField(primary_key=True)
    nombre_completo = models.CharField(max_length=100)
    correo_electronico = models.CharField(unique=True, max_length=100)
    contrasena = models.TextField()
    rol = models.CharField(max_length=20, default='Profesor')

    class Meta:
        managed = False
        db_table = 'usuarios'

class AnioAcademico(models.Model):
    anio = models.CharField(max_length=10, unique=True)
    activo = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        if self.activo:
            # Si activamos este año, desactivamos todos los demás automáticamente
            AnioAcademico.objects.exclude(pk=self.pk).update(activo=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.anio

    class Meta:
        db_table = 'anioacademico'


class HojaSemestre(models.Model):
    nombre = models.CharField(max_length=50)
    anio = models.ForeignKey(AnioAcademico, on_delete=models.CASCADE)

    class Meta:
        db_table = 'hojasemestre'
# 6. ASIGNACIONES (Esta NO lleva managed=False para que Django cree la tabla)
class AsignacionesClases(models.Model):
    id_asignacion = models.AutoField(primary_key=True)
    id_sala = models.ForeignKey(Salas, on_delete=models.DO_NOTHING, db_column='id_sala')
    id_bloque = models.ForeignKey(BloquesHorarios, on_delete=models.DO_NOTHING, db_column='id_bloque')
    dia_semana = models.CharField(max_length=15)
    nombre_curso = models.CharField(max_length=100)
    
    # Mantenemos este para compatibilidad con lo que ya tienes
    nombre_profesor = models.CharField(max_length=100)
    
    # --- NUEVOS CAMPOS PARA EL ROL ADMINISTRATIVO ---
    
    # 1. Relación real con el usuario para poder buscar profes
    id_profesor_asignado = models.ForeignKey(
        'Usuarios', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        db_column='id_profesor_asignado_id'
    )
    
    # 2. El nombre de la "Hoja" (Semestre)
    hoja = models.ForeignKey(HojaSemestre, on_delete=models.CASCADE, null=True)    
    # 3. Color único para diferenciar ramos en la vista comprimida
    color_hex = models.CharField(max_length=7, default="#0d6efd")

    class Meta:
            db_table = 'asignaciones_clases'
            # Esto prohíbe que exista más de una fila con el mismo Profe + Día + Bloque + Hoja
            unique_together = ('id_profesor_asignado', 'dia_semana', 'id_bloque', 'hoja')

# En salas_app/models.py

class DisponibilidadDocente(models.Model):
    id_disponibilidad = models.AutoField(primary_key=True)
    id_usuario = models.ForeignKey(Usuarios, on_delete=models.CASCADE)
    dia_semana = models.CharField(max_length=20)
    id_bloque = models.ForeignKey(BloquesHorarios, on_delete=models.CASCADE)
    # NUEVO: Relación con el año
    id_anio = models.ForeignKey(AnioAcademico, on_delete=models.CASCADE, null=True)

    class Meta:
        db_table = 'disponibilidaddocente'