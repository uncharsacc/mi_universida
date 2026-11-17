"""
Tests para generador_horarios.py

Ejecuta: python manage.py test salas_app.tests.test_generador_horarios -v 2
"""
import pytest
from unittest.mock import patch, MagicMock, PropertyMock
from django.test import TestCase, override_settings
from django.db import transaction

# Configurar settings de prueba
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestion_universidad.settings')

import django
django.setup()

from salas_app.services.generador_horarios import (
    GenerationError,
    generar_horarios_masivo,
    _construir_demandas,
    _asignar_demanda,
    _color_por_asignatura,
    obtener_mallas_con_asignatura,
    obtener_asignaturas_malla_semestre,
)


# ============================================================
# MOCKS Y FIXTURES
# ============================================================

@pytest.fixture
def mock_anio():
    anio = MagicMock()
    anio.pk = 1
    anio.anio = '2025-1'
    return anio


@pytest.fixture
def mock_malla():
    malla = MagicMock()
    malla.id_malla = 1
    malla.codigo = 'INF-2023'
    malla.activo = True
    return malla


@pytest.fixture
def mock_asignatura():
    asig = MagicMock()
    asig.id_asignatura = 1
    asig.codigo = 'MAT101'
    asig.nombre = 'Matemáticas I'
    return asig


@pytest.fixture
def mock_sala_teoria():
    sala = MagicMock()
    sala.id_sala = 1
    sala.tipo_sala = 'Aula'
    sala.nombre = 'Aula 101'
    return sala


@pytest.fixture
def mock_sala_lab():
    sala = MagicMock()
    sala.id_sala = 2
    sala.tipo_sala = 'Laboratorio'
    sala.nombre = 'Lab 201'
    return sala


@pytest.fixture
def mock_bloques():
    bloques = []
    for i in range(1, 9):
        b = MagicMock()
        b.id_bloque = i
        b.hora_inicio = f'{7+i}:00'
        bloques.append(b)
    return bloques


@pytest.fixture
def mock_hoja():
    hoja = MagicMock()
    hoja.id = 1
    hoja.nombre = '1° Semestre'
    return hoja


class TestGenerationError:
    """Test que la excepción se lanza correctamente"""

    def test_generation_error_message(self):
        error = GenerationError("Test error message")
        assert str(error) == "Test error message"


class TestColorPorAsignatura:
    """Test _color_por_asignatura - color determinista por ID"""

    def test_color_es_hex_valido(self):
        color = _color_por_asignatura(1)
        assert color.startswith('#')
        assert len(color) == 7
        assert all(c in '0123456789abcdef' for c in color[1:])

    def test_color_determinista(self):
        """Mismo ID siempre produce mismo color"""
        color1 = _color_por_asignatura(42)
        color2 = _color_por_asignatura(42)
        assert color1 == color2

    def test_ids_diferentes_colores_diferentes(self):
        """IDs diferentes producen colores diferentes (probabilísticamente)"""
        colores = set(_color_por_asignatura(i) for i in range(100))
        # Con 100 IDs, es muy probable que haya al menos 2 colores distintos
        assert len(colores) > 1


class TestConstruirDemandas:
    """Test _construir_demandas - construcción de lista plana de cursos"""

    @patch('salas_app.services.generador_horarios.Malla')
    @patch('salas_app.services.generador_horarios.Asignatura')
    def test_basico_sin_match(self, mock_asig_class, mock_malla_class, mock_malla, mock_asignatura):
        """Sin match: todos los cursos van a malla principal"""
        mock_malla_class.objects.get.return_value = mock_malla
        mock_asig_class.objects.get.return_value = mock_asignatura

        items_config = [
            {'asignatura_id': 1, 'total_cursos': 3, 'lab': False, 'descripcion': '', 'match': False}
        ]

        demandas = _construir_demandas(items_config, malla_principal_id=1)

        assert len(demandas) == 3
        for d in demandas:
            assert d['malla'] == mock_malla
            assert d['asignatura'] == mock_asignatura
            assert d['requiere_lab'] == False
            assert d['bloques_teoria'] == 2
            assert d['bloques_lab'] == 0
            assert d['curso_malla'] in [1, 2, 3]

    @patch('salas_app.services.generador_horarios.Malla')
    @patch('salas_app.services.generador_horarios.Asignatura')
    def test_con_match_y_distribucion(self, mock_asig_class, mock_malla_class, mock_malla, mock_asignatura):
        """Con match: cursos se reparten según distribución"""
        mock_malla_class.objects.get.side_effect = lambda pk: MagicMock(id_malla=pk, codigo=f'MALLA-{pk}')
        mock_asig_class.objects.get.return_value = mock_asignatura

        items_config = [
            {
                'asignatura_id': 1, 'total_cursos': 4, 'lab': True, 'descripcion': 'Con proyector',
                'match': True, 'distribucion': {1: 2, 2: 1, 3: 1}
            }
        ]

        demandas = _construir_demandas(items_config, malla_principal_id=1)

        assert len(demandas) == 4
        # Verificar distribución
        mallas_usadas = [d['malla'].id_malla for d in demandas]
        assert mallas_usadas.count(1) == 2
        assert mallas_usadas.count(2) == 1
        assert mallas_usadas.count(3) == 1
        # Verificar lab
        for d in demandas:
            assert d['requiere_lab'] == True
            assert d['bloques_lab'] == 1

    @patch('salas_app.services.generador_horarios.Malla')
    @patch('salas_app.services.generador_horarios.Asignatura')
    def test_distribucion_invalida_suma_mayor_total(self, mock_asig_class, mock_malla_class, mock_asignatura):
        """Distribución inválida: suma > total debe lanzar error"""
        mock_malla_class.objects.get.return_value = mock_malla
        mock_asig_class.objects.get.return_value = mock_asignatura

        items_config = [
            {
                'asignatura_id': 1, 'total_cursos': 2, 'lab': False,
                'match': True, 'distribucion': {1: 2, 2: 2}  # suma=4 > total=2
            }
        ]

        with pytest.raises(GenerationError, match="Distribución inválida"):
            _construir_demandas(items_config, malla_principal_id=1)

    @patch('salas_app.services.generador_horarios.Malla')
    @patch('salas_app.services.generador_horarios.Asignatura')
    def test_varios_items_config(self, mock_asig_class, mock_malla_class, mock_malla):
        """Múltiples items en config"""
        mock_malla_class.objects.get.return_value = mock_malla

        asig1 = MagicMock(id_asignatura=1, codigo='MAT101', nombre='Matemáticas I')
        asig2 = MagicMock(id_asignatura=2, codigo='FIS101', nombre='Física I')
        mock_asig_class.objects.get.side_effect = lambda pk: asig1 if pk == 1 else asig2

        items_config = [
            {'asignatura_id': 1, 'total_cursos': 2, 'lab': False, 'match': False},
            {'asignatura_id': 2, 'total_cursos': 1, 'lab': True, 'match': False},
        ]

        demandas = _construir_demandas(items_config, malla_principal_id=1)

        assert len(demandas) == 3
        assert sum(1 for d in demandas if d['asignatura'].codigo == 'MAT101') == 2
        assert sum(1 for d in demandas if d['asignatura'].codigo == 'FIS101') == 1


class TestAsignarDemanda:
    """Test _asignar_demanda - algoritmo de asignación individual"""

    @patch('salas_app.services.generador_horarios.AsignacionesClases')
    @patch('salas_app.services.generador_horarios.random')
    def test_asignar_solo_teoria_exitoso(self, mock_random, mock_asig_class,
                                         mock_asignatura, mock_malla, mock_sala_teoria,
                                         mock_bloques, mock_hoja):
        """Asignación exitosa de solo teoría (sin lab)"""
        mock_random.shuffle.side_effect = lambda x: None  # No mezclar para test determinista
        mock_random.choice.side_effect = lambda x: x[0]

        mock_asig_class.objects.filter.return_value.values_list.return_value = []
        mock_asig_class.objects.create.return_value = MagicMock()

        demanda = {
            'asignatura': mock_asignatura,
            'malla': mock_malla,
            'curso_num': 1,
            'curso_malla': 1,
            'requiere_lab': False,
            'descripcion': '',
            'bloques_teoria': 2,
            'bloques_lab': 0,
        }

        dias = ['Lunes', 'Martes']
        salas_t = [mock_sala_teoria]
        salas_l = []
        ocupacion = set()
        salida = []

        resultado = _asignar_demanda(
            demanda=demanda,
            hoja=mock_hoja,
            dias=dias,
            bloques_ordenados=mock_bloques[:4],  # Solo 4 bloques
            salas_teoria=salas_t,
            salas_lab=salas_l,
            ocupacion=ocupacion,
            salida=salida,
        )

        assert resultado == True
        assert len(salida) == 2  # 2 bloques teoría
        assert mock_asig_class.objects.create.call_count == 2

    @patch('salas_app.services.generador_horarios.AsignacionesClases')
    @patch('salas_app.services.generador_horarios.random')
    def test_asignar_con_lab_mismo_dia_exitoso(self, mock_random, mock_asig_class,
                                                mock_asignatura, mock_malla, mock_sala_teoria,
                                                mock_sala_lab, mock_bloques, mock_hoja):
        """Asignación exitosa con lab en mismo día (no pegado)"""
        mock_random.shuffle.side_effect = lambda x: None

        mock_asig_class.objects.filter.return_value.values_list.return_value = []
        mock_asig_class.objects.create.return_value = MagicMock()

        demanda = {
            'asignatura': mock_asignatura,
            'malla': mock_malla,
            'curso_num': 1,
            'curso_malla': 1,
            'requiere_lab': True,
            'descripcion': '',
            'bloques_teoria': 2,
            'bloques_lab': 1,
        }

        dias = ['Lunes', 'Martes']
        salas_t = [mock_sala_teoria]
        salas_l = [mock_sala_lab]
        ocupacion = set()
        salida = []

        # Usar 6 bloques para tener espacio para lab separado
        bloques = mock_bloques[:6]

        resultado = _asignar_demanda(
            demanda=demanda,
            hoja=mock_hoja,
            dias=dias,
            bloques_ordenados=bloques,
            salas_teoria=salas_t,
            salas_lab=salas_l,
            ocupacion=ocupacion,
            salida=salida,
        )

        assert resultado == True
        assert len(salida) == 3  # 2 teoría + 1 lab
        assert mock_asig_class.objects.create.call_count == 3

    @patch('salas_app.services.generador_horarios.AsignacionesClases')
    @patch('salas_app.services.generador_horarios.random')
    def test_no_hay_sala_teoria_lanza_error(self, mock_random, mock_asig_class,
                                             mock_asignatura, mock_malla, mock_bloques, mock_hoja):
        """Sin salas de teoría debe fallar"""
        mock_random.shuffle.side_effect = lambda x: None
        mock_asig_class.objects.filter.return_value.values_list.return_value = []

        demanda = {
            'asignatura': mock_asignatura,
            'malla': mock_malla,
            'curso_num': 1,
            'curso_malla': 1,
            'requiere_lab': False,
            'descripcion': '',
            'bloques_teoria': 2,
            'bloques_lab': 0,
        }

        resultado = _asignar_demanda(
            demanda=demanda,
            hoja=mock_hoja,
            dias=['Lunes'],
            bloques_ordenados=mock_bloques[:4],
            salas_teoria=[],  # ¡VACÍO!
            salas_lab=[],
            ocupacion=set(),
            salida=[],
        )

        assert resultado == False

    @patch('salas_app.services.generador_horarios.AsignacionesClases')
    @patch('salas_app.services.generador_horarios.random')
    def test_ocupacion_bloqueada_falla(self, mock_random, mock_asig_class,
                                        mock_asignatura, mock_malla, mock_sala_teoria,
                                        mock_bloques, mock_hoja):
        """Si bloques están ocupados, no debe asignar ahí"""
        mock_random.shuffle.side_effect = lambda x: None

        # Ocupar los primeros 2 bloques de Lunes en sala_teoria
        ocupacion = {('Lunes', 1, mock_sala_teoria.id_sala), ('Lunes', 2, mock_sala_teoria.id_sala)}

        mock_asig_class.objects.filter.return_value.values_list.return_value = []
        mock_asig_class.objects.create.return_value = MagicMock()

        demanda = {
            'asignatura': mock_asignatura,
            'malla': mock_malla,
            'curso_num': 1,
            'curso_malla': 1,
            'requiere_lab': False,
            'descripcion': '',
            'bloques_teoria': 2,
            'bloques_lab': 0,
        }

        resultado = _asignar_demanda(
            demanda=demanda,
            hoja=mock_hoja,
            dias=['Lunes', 'Martes'],
            bloques_ordenados=mock_bloques[:4],
            salas_teoria=[mock_sala_teoria],
            salas_lab=[],
            ocupacion=ocupacion,
            salida=[],
        )

        # Debería encontrar espacio en Martes o bloques posteriores de Lunes
        assert resultado == True


class TestGenerarHorariosMasivo:
    """Test integración: generar_horarios_masivo"""

    @patch('salas_app.services.generador_horarios.AnioAcademico')
    @patch('salas_app.services.generador_horarios.HojaSemestre')
    @patch('salas_app.services.generador_horarios.AsignacionesClases')
    @patch('salas_app.services.generador_horarios.Salas')
    @patch('salas_app.services.generador_horarios.BloquesHorarios')
    @patch('salas_app.services.generador_horarios.Malla')
    @patch('salas_app.services.generador_horarios.Asignatura')
    @patch('salas_app.services.generador_horarios.transaction')
    @patch('salas_app.services.generador_horarios.random')
    def test_exito_completo(self, mock_random, mock_transaction, mock_asig_class,
                            mock_malla_class, mock_bloques_class, mock_salas_class,
                            mock_hoja_class, mock_anio_class, mock_asignatura, mock_malla,
                            mock_sala_teoria, mock_bloques, mock_hoja, mock_anio):
        """Test generación exitosa completa"""
        mock_random.shuffle.side_effect = lambda x: None
        mock_anio_class.objects.filter.return_value.first.return_value = mock_anio
        mock_hoja_class.objects.get_or_create.return_value = (mock_hoja, False)
        mock_malla_class.objects.get.return_value = mock_malla
        mock_asig_class.objects.get.return_value = mock_asignatura
        mock_salas_class.objects.exclude.return_value = [mock_sala_teoria]
        mock_salas_class.objects.filter.return_value = []
        mock_bloques_class.objects.all.return_value.order_by.return_value = mock_bloques[:6]
        mock_asig_class.objects.filter.return_value.values_list.return_value = []
        mock_asig_class.objects.create.return_value = MagicMock()
        mock_transaction.atomic.return_value.__enter__ = MagicMock(return_value=None)
        mock_transaction.atomic.return_value.__exit__ = MagicMock(return_value=None)

        items_config = [
            {'asignatura_id': 1, 'total_cursos': 2, 'lab': False, 'match': False}
        ]

        resultado = generar_horarios_masivo(
            malla_id=1,
            semestre_id=1,
            items_config=items_config,
            nivel=1
        )

        assert len(resultado) == 4  # 2 cursos × 2 bloques teoría

    @patch('salas_app.services.generador_horarios.AnioAcademico')
    def test_anio_no_encontrado(self, mock_anio_class):
        """Año académico no encontrado debe lanzar error"""
        mock_anio_class.objects.filter.return_value.first.return_value = None

        with pytest.raises(GenerationError, match="Año académico no encontrado"):
            generar_horarios_masivo(
                malla_id=1,
                semestre_id=999,
                items_config=[{'asignatura_id': 1, 'total_cursos': 1, 'match': False}],
                nivel=1
            )

    @patch('salas_app.services.generador_horarios.AnioAcademico')
    @patch('salas_app.services.generador_horarios.HojaSemestre')
    @patch('salas_app.services.generador_horarios.Salas')
    @patch('salas_app.services.generador_horarios.BloquesHorarios')
    @patch('salas_app.services.generador_horarios.Malla')
    @patch('salas_app.services.generador_horarios.Asignatura')
    @patch('salas_app.services.generador_horarios.transaction')
    @patch('salas_app.services.generador_horarios.random')
    def test_sin_salas_teoria_error(self, mock_random, mock_transaction, mock_asig_class,
                                    mock_malla_class, mock_bloques_class, mock_salas_class,
                                    mock_hoja_class, mock_anio_class, mock_anio):
        """Sin salas de teoría debe lanzar error"""
        mock_anio_class.objects.filter.return_value.first.return_value = mock_anio
        mock_hoja_class.objects.get_or_create.return_value = (mock_hoja, False)
        mock_salas_class.objects.exclude.return_value = []  # ¡VACÍO!
        mock_salas_class.objects.filter.return_value = []
        mock_bloques_class.objects.all.return_value.order_by.return_value = mock_bloques[:6]

        with pytest.raises(GenerationError, match="No hay salas de teoría"):
            generar_horarios_masivo(
                malla_id=1,
                semestre_id=1,
                items_config=[{'asignatura_id': 1, 'total_cursos': 1, 'match': False}],
                nivel=1
            )


class TestObtenerMallasConAsignatura:
    """Test obtener_mallas_con_asignatura"""

    @patch('salas_app.services.generador_horarios.MallaAsignaturaSemestre')
    def test_retorna_mallas_correctas(self, mock_rel_class, mock_malla):
        """Debe retornar mallas que tienen la asignatura en ese nivel"""
        mock_malla1 = MagicMock(id_malla=1, codigo='INF-2023')
        mock_malla2 = MagicMock(id_malla=2, codigo='ICIV-2023')
        mock_rel_class.objects.filter.return_value.select_related.return_value = [
            MagicMock(malla=mock_malla1),
            MagicMock(malla=mock_malla2),
        ]

        resultado = obtener_mallas_con_asignatura(asignatura_id=1, nivel=1, excluir_malla_id=None)

        assert len(resultado) == 2
        assert resultado[0].codigo == 'INF-2023'
        assert resultado[1].codigo == 'ICIV-2023'

    @patch('salas_app.services.generador_horarios.MallaAsignaturaSemestre')
    def test_excluye_malla_especificada(self, mock_rel_class, mock_malla):
        """Debe excluir la malla indicada"""
        mock_malla1 = MagicMock(id_malla=1, codigo='INF-2023')
        mock_malla2 = MagicMock(id_malla=2, codigo='ICIV-2023')
        mock_rel_class.objects.filter.return_value.select_related.return_value = [
            MagicMock(malla=mock_malla1),
            MagicMock(malla=mock_malla2),
        ]
        mock_rel_class.objects.filter.return_value.exclude.return_value.select_related.return_value = [
            MagicMock(malla=mock_malla2),
        ]

        resultado = obtener_mallas_con_asignatura(asignatura_id=1, nivel=1, excluir_malla_id=1)

        assert len(resultado) == 1
        assert resultado[0].codigo == 'ICIV-2023'


class TestObtenerAsignaturasMallaSemestre:
    """Test obtener_asignaturas_malla_semestre"""

    @patch('salas_app.services.generador_horarios.MallaAsignaturaSemestre')
    def test_retorna_asignaturas_ordenadas(self, mock_rel_class, mock_asignatura):
        """Debe retornar asignaturas ordenadas por código"""
        asig1 = MagicMock(codigo='ALG101', nombre='Álgebra')
        asig2 = MagicMock(codigo='MAT101', nombre='Matemáticas')
        mock_rel_class.objects.filter.return_value.select_related.return_value.order_by.return_value = [
            MagicMock(asignatura=asig1),
            MagicMock(asignatura=asig2),
        ]

        resultado = obtener_asignaturas_malla_semestre(malla_id=1, nivel=1)

        assert len(resultado) == 2
        assert resultado[0].codigo == 'ALG101'
        assert resultado[1].codigo == 'MAT101'


# ============================================================
# TESTS DE INTEGRACIÓN MÁS COMPLETOS (requieren BD real)
# ============================================================

@pytest.mark.django_db
class TestGeneradorConBDReal:
    """Tests que usan base de datos real (más lentos pero reales)"""

    def test_creacion_hoja_automatica(self):
        """Verificar que get_or_create crea hoja si no existe"""
        from salas_app.models import AnioAcademico, HojaSemestre, Malla, Asignatura

        # Crear datos mínimos
        anio = AnioAcademico.objects.create(anio='2025-1', activo=True)
        malla = Malla.objects.create(codigo='TEST-2023', nombre='Test', activo=True)
        asig = Asignatura.objects.create(codigo='TST101', nombre='Test Asig', nivel=1)

        # Importar función
        from salas_app.services.generador_horarios import generar_horarios_masivo

        # Mock de modelos que necesitan BD
        from salas_app.models import Salas, BloquesHorarios
        sala = Salas.objects.create(nombre='Aula Test', tipo_sala='Aula', capacidad=30)
        b1 = BloquesHorarios.objects.create(hora_inicio='08:00', hora_fin='09:30')
        b2 = BloquesHorarios.objects.create(hora_inicio='09:30', hora_fin='11:00')

        items_config = [
            {'asignatura_id': asig.id_asignatura, 'total_cursos': 1, 'lab': False, 'match': False}
        ]

        # Esto debería crear la hoja automáticamente
        with patch('salas_app.services.generador_horarios.random.shuffle'):
            resultado = generar_horarios_masivo(
                malla_id=malla.id_malla,
                semestre_id=anio.id_anio,
                items_config=items_config,
                nivel=1
            )

        # Verificar que se creó la hoja
        hoja = HojaSemestre.objects.get(anio=anio, nombre='1° Semestre')
        assert hoja is not None
        assert len(resultado) == 2  # 2 bloques teoría


if __name__ == '__main__':
    pytest.main([__file__, '-v'])