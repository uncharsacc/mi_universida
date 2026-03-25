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

# 6. ASIGNACIONES (Esta NO lleva managed=False para que Django cree la tabla)
class AsignacionesClases(models.Model):
    id_asignacion = models.AutoField(primary_key=True)
    id_sala = models.ForeignKey(Salas, on_delete=models.DO_NOTHING, db_column='id_sala')
    id_bloque = models.ForeignKey(BloquesHorarios, on_delete=models.DO_NOTHING, db_column='id_bloque')
    dia_semana = models.CharField(max_length=15)
    nombre_curso = models.CharField(max_length=100)
    nombre_profesor = models.CharField(max_length=100)

    class Meta:
        db_table = 'asignaciones_clases'
        constraints = [
            models.UniqueConstraint(fields=['id_sala', 'id_bloque', 'dia_semana'], name='sin_choque_sala'),
            models.UniqueConstraint(fields=['nombre_profesor', 'id_bloque', 'dia_semana'], name='profesor_un_lugar_a_la_vez'),
        ]