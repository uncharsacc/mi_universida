from django import forms
from .models import AsignacionesClases, DisponibilidadDocente, AnioAcademico, HojaSemestre, Usuarios, Salas, BloquesHorarios


class ReservaForm(forms.ModelForm):
    """Formulario para que el profesor cree su propia reserva manual"""
    class Meta:
        model = AsignacionesClases
        fields = ['id_sala', 'id_bloque', 'dia_semana', 'nombre_curso']
        widgets = {
            'id_sala': forms.HiddenInput(),
            'id_bloque': forms.HiddenInput(),
            'dia_semana': forms.HiddenInput(),
            'nombre_curso': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: Cálculo I'
            }),
        }

    def __init__(self, *args, **kwargs):
        self.profesor_nombre = kwargs.pop('profesor_nombre', None)
        self.hoja = kwargs.pop('hoja', None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        if self.profesor_nombre and self.hoja:
            id_bloque = cleaned_data.get('id_bloque')
            dia_semana = cleaned_data.get('dia_semana')
            if id_bloque and dia_semana:
                choque = AsignacionesClases.objects.filter(
                    nombre_profesor=self.profesor_nombre,
                    id_bloque=id_bloque,
                    dia_semana=dia_semana,
                    hoja=self.hoja
                ).exists()
                if choque:
                    raise forms.ValidationError(
                        f"Ya tienes una clase asignada el {dia_semana} en este bloque."
                    )
        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.nombre_profesor = self.profesor_nombre
        instance.hoja = self.hoja
        if commit:
            instance.save()
        return instance


class ReservaAdminForm(forms.ModelForm):
    """Formulario para que el admin asigne clases a cualquier profesor"""
    class Meta:
        model = AsignacionesClases
        fields = ['id_sala', 'id_bloque', 'dia_semana', 'nombre_curso', 'id_profesor_asignado', 'color_hex']
        widgets = {
            'id_sala': forms.HiddenInput(),
            'id_bloque': forms.HiddenInput(),
            'dia_semana': forms.HiddenInput(),
            'nombre_curso': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: Redes II'
            }),
            'id_profesor_asignado': forms.Select(attrs={'class': 'form-select'}),
            'color_hex': forms.TextInput(attrs={
                'type': 'color',
                'class': 'form-control form-control-color w-100',
                'value': '#0d6efd'
            }),
        }

    def __init__(self, *args, **kwargs):
        self.hoja = kwargs.pop('hoja', None)
        super().__init__(*args, **kwargs)
        # Solo profesores (no administradores ni secretarios)
        self.fields['id_profesor_asignado'].queryset = Usuarios.objects.filter(
            rol__iexact='profesor'
        ).order_by('nombre_completo')

    def clean(self):
        cleaned_data = super().clean()
        if self.hoja:
            id_profesor = cleaned_data.get('id_profesor_asignado')
            id_bloque = cleaned_data.get('id_bloque')
            dia_semana = cleaned_data.get('dia_semana')

            if id_profesor and id_bloque and dia_semana:
                # Choque de horario del profesor en TODO el año
                choque_profe = AsignacionesClases.objects.filter(
                    id_profesor_asignado=id_profesor,
                    dia_semana=dia_semana,
                    id_bloque=id_bloque,
                    hoja__anio=self.hoja.anio
                ).exists()

                if choque_profe:
                    raise forms.ValidationError(
                        f"El profesor ya tiene una clase asignada el {dia_semana} en este bloque."
                    )

                # Validar disponibilidad del profesor
                from .models import DisponibilidadDocente
                esta_disponible = DisponibilidadDocente.objects.filter(
                    id_usuario=id_profesor,
                    dia_semana=dia_semana,
                    id_bloque=id_bloque,
                    id_anio=self.hoja.anio
                ).exists()

                if not esta_disponible:
                    raise forms.ValidationError(
                        f"El profesor no tiene marcado el {dia_semana} en este bloque como disponible."
                    )
        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.hoja = self.hoja
        if instance.id_profesor_asignado:
            instance.nombre_profesor = instance.id_profesor_asignado.nombre_completo
        if commit:
            instance.save()
        return instance


class EditarReservaForm(forms.ModelForm):
    """Formulario para editar una reserva existente (solo admin)"""

    id_profesor_asignado = forms.ModelChoiceField(
        queryset=Usuarios.objects.none(),  # Se define en __init__
        required=False,
        empty_label="SIN ASIGNAR",
        widget=forms.Select(attrs={'class': 'form-select'}),
        to_field_name='id_usuario'
    )

    class Meta:
        model = AsignacionesClases
        fields = ['nombre_curso', 'id_profesor_asignado']
        widgets = {
            'nombre_curso': forms.TextInput(attrs={'class': 'form-control fw-bold'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['id_profesor_asignado'].queryset = Usuarios.objects.filter(
            rol__iexact='profesor'
        ).order_by('nombre_completo')


class DisponibilidadForm(forms.Form):
    """Formulario para marcar/desmarcar disponibilidad del profesor"""
    dia = forms.ChoiceField(choices=[
        ('Lunes', 'Lunes'), ('Martes', 'Martes'), ('Miércoles', 'Miércoles'),
        ('Jueves', 'Jueves'), ('Viernes', 'Viernes'), ('Sábado', 'Sábado'),
    ])
    bloque_id = forms.IntegerField()
    anio_id = forms.IntegerField()


class AsistenteForm(forms.Form):
    """Formulario unificado para el Asistente Inteligente (1 POST atómico)"""
    nombre_curso = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ej: Álgebra Lineal'
        })
    )
    cant_bloques = forms.ChoiceField(
        choices=[(1, '1 Bloque'), (2, '2 Bloques'), (3, '3 Bloques')],
        widget=forms.Select(attrs={'class': 'form-select'}),
        initial=2
    )
    check_lab = forms.BooleanField(required=False, widget=forms.CheckboxInput(attrs={
        'class': 'form-check-input'
    }))
    hoja_id = forms.IntegerField(required=False, widget=forms.HiddenInput())

    def clean_nombre_curso(self):
        nombre = self.cleaned_data['nombre_curso'].strip()
        if not nombre:
            raise forms.ValidationError("El nombre de la asignatura es obligatorio.")
        return nombre


class AnioSemestreForm(forms.Form):
    """Formulario unificado para crear año académico y semestres"""
    MODO_CHOICES = [
        ('anio', 'Crear Año Académico (genera 2 semestres)'),
        ('semestre', 'Crear Semestre suelto en año existente'),
    ]
    modo = forms.ChoiceField(choices=MODO_CHOICES, widget=forms.RadioSelect)

    # Para modo 'anio'
    nuevo_anio = forms.IntegerField(
        required=False,
        min_value=2020,
        max_value=2035,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ej: 2026'
        })
    )

    # Para modo 'semestre'
    anio_id = forms.ModelChoiceField(
        queryset=AnioAcademico.objects.all().order_by('-anio'),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
        empty_label="-- Seleccionar año --"
    )
    nombre_semestre = forms.ChoiceField(
        choices=[('1° Semestre', '1° Semestre'), ('2° Semestre', '2° Semestre')],
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    def clean(self):
        cleaned_data = super().clean()
        modo = cleaned_data.get('modo')

        if modo == 'anio':
            nuevo_anio = cleaned_data.get('nuevo_anio')
            if not nuevo_anio:
                raise forms.ValidationError("Debe ingresar el año.")
            anio_1 = f"{nuevo_anio}-1"
            anio_2 = f"{nuevo_anio}-2"
            if AnioAcademico.objects.filter(anio__in=[anio_1, anio_2]).exists():
                raise forms.ValidationError(f"El año {nuevo_anio} (semestres {anio_1}/{anio_2}) ya existe.")

        elif modo == 'semestre':
            if not cleaned_data.get('anio_id'):
                raise forms.ValidationError("Debe seleccionar un año académico.")
            if not cleaned_data.get('nombre_semestre'):
                raise forms.ValidationError("Debe seleccionar el semestre.")

            # Verificar que no exista ya ese semestre en ese año
            anio = cleaned_data['anio_id']
            nombre = cleaned_data['nombre_semestre']
            if HojaSemestre.objects.filter(anio=anio, nombre=nombre).exists():
                raise forms.ValidationError(f"El semestre '{nombre}' ya existe en el año {anio.anio}.")

        return cleaned_data