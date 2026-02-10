"""
Tests para utils/forms.py - Transformacion de datos para mail merge

Estos tests verifican:
- Aplanamiento de datos de paciente desde ficha
- Aplanamiento de datos de sesion
- Campos calculados y aliases
- Manejo de datos faltantes
- Transformaciones especificas (dias dialisis, medicamentos)

NOTA: Usa directorios temporales con datos ficticios.
"""

import pytest
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

from utils.forms import FormsTransformer


class TestFormsTransformerInit:
    """Tests para inicializacion"""

    def test_init_default_dir(self):
        """Usa directorio por defecto si no se especifica"""
        transformer = FormsTransformer()
        assert transformer.base_data_dir is not None

    def test_init_custom_dir(self, temp_data_dir):
        """Acepta directorio personalizado"""
        transformer = FormsTransformer(temp_data_dir)
        assert transformer.base_data_dir == temp_data_dir


class TestFormsTransformerFlattenPatient:
    """Tests para flatten_patient_data()"""

    def test_flatten_loads_informacion_general(self, temp_patient_dir):
        """Carga datos de informacion_general.json"""
        transformer = FormsTransformer(temp_patient_dir.parent)
        patient = {"run": "12345678-9"}

        result = transformer.flatten_patient_data(patient)

        assert "nombres" in result
        assert result["nombres"] == "Juan Carlos"
        assert "apellidos" in result
        assert result["apellidos"] == "Perez Lopez"

    def test_flatten_dias_dialisis_lmv(self, temp_patient_dir):
        """Transforma dias_dialisis LMV"""
        transformer = FormsTransformer(temp_patient_dir.parent)
        patient = {"run": "12345678-9"}

        result = transformer.flatten_patient_data(patient)

        assert result["dias_dialisis"] == "lunes, miércoles y viernes"

    def test_flatten_turno_lowercase(self, temp_patient_dir):
        """Turno se convierte a minusculas"""
        transformer = FormsTransformer(temp_patient_dir.parent)
        patient = {"run": "12345678-9"}

        result = transformer.flatten_patient_data(patient)

        assert result["turno"] == "mañana"

    def test_flatten_antecedentes_as_newlines(self, temp_patient_dir):
        """Antecedentes morbidos se unen con saltos de linea"""
        transformer = FormsTransformer(temp_patient_dir.parent)
        patient = {"run": "12345678-9"}

        result = transformer.flatten_patient_data(patient)

        assert "\n" in result["antecedentes_morbidos"]
        assert "Diabetes Mellitus 2" in result["antecedentes_morbidos"]

    def test_flatten_antecedentes_inline(self, temp_patient_dir):
        """Crea version inline con comas"""
        transformer = FormsTransformer(temp_patient_dir.parent)
        patient = {"run": "12345678-9"}

        result = transformer.flatten_patient_data(patient)

        assert "antecedentes_morbidos_inline" in result
        assert ", " in result["antecedentes_morbidos_inline"]

    def test_flatten_acceso_vascular(self, temp_patient_dir):
        """Carga datos de acceso vascular"""
        transformer = FormsTransformer(temp_patient_dir.parent)
        patient = {"run": "12345678-9"}

        result = transformer.flatten_patient_data(patient)

        assert "acceso_tipo" in result
        assert result["acceso_tipo"] == "FAV"
        assert "acceso_ubicacion" in result

    def test_flatten_tratamiento_farmacologico(self, temp_patient_dir):
        """Mapea medicamentos activos a campos individuales con viñeta"""
        transformer = FormsTransformer(temp_patient_dir.parent)
        patient = {"run": "12345678-9"}

        result = transformer.flatten_patient_data(patient)

        # Medicamentos activos en formato listado con viñeta
        assert "medicamento_nombre" in result
        assert "Eritropoyetina" in result["medicamento_nombre"]
        assert "Venofer" in result["medicamento_nombre"]

        assert "medicamento_dosis" in result
        assert "medicamento_estado" in result

    def test_flatten_examenes_latest_month(self, temp_patient_dir):
        """Carga examenes del mes mas reciente con datos"""
        transformer = FormsTransformer(temp_patient_dir.parent)
        patient = {"run": "12345678-9"}

        result = transformer.flatten_patient_data(patient)

        # Enero 2024 tiene datos
        assert "exam_fecha" in result
        assert "ene" in result["exam_fecha"] or "2024" in result["exam_fecha"]

    def test_flatten_patient_not_found(self, temp_data_dir):
        """Retorna dict vacio para paciente sin datos"""
        transformer = FormsTransformer(temp_data_dir)
        patient = {"run": "99999999-9"}

        result = transformer.flatten_patient_data(patient)

        # Debe retornar dict (no lanzar excepcion)
        assert isinstance(result, dict)

    def test_flatten_handles_none_values(self, temp_data_dir):
        """Maneja valores None en JSON"""
        rut = "11111111-1"
        patient_dir = temp_data_dir / rut / "ficha"
        patient_dir.mkdir(parents=True)

        # JSON con valores None
        info = {"nombres": "Test", "apellidos": None, "edad": None}
        with open(patient_dir / "informacion_general.json", 'w') as f:
            json.dump(info, f)

        transformer = FormsTransformer(temp_data_dir)
        result = transformer.flatten_patient_data({"run": rut})

        assert result["nombres"] == "Test"
        assert result["apellidos"] == ""  # None -> ""


class TestFormsTransformerAddCompatibleFields:
    """Tests para _add_template_compatible_fields()"""

    def test_ficha_id_loaded(self, temp_patient_dir):
        """ficha_id se carga desde informacion_general"""
        transformer = FormsTransformer(temp_patient_dir.parent)
        patient = {"run": "12345678-9"}

        result = transformer.flatten_patient_data(patient)

        assert "ficha_id" in result
        assert result["ficha_id"] == "HD-001"

    def test_antecedentes_loaded(self, temp_patient_dir):
        """antecedentes_morbidos se carga correctamente"""
        transformer = FormsTransformer(temp_patient_dir.parent)
        patient = {"run": "12345678-9"}

        result = transformer.flatten_patient_data(patient)

        assert "antecedentes_morbidos" in result
        assert "Diabetes" in result["antecedentes_morbidos"]

    def test_infers_trocar_types(self, temp_patient_dir):
        """Infiere tipo de trocar desde acceso_tipo"""
        transformer = FormsTransformer(temp_patient_dir.parent)
        patient = {"run": "12345678-9"}

        result = transformer.flatten_patient_data(patient)

        # FAV es fistula nativa
        assert result["trocar_nativa"] == "X"
        assert result["trocar_protesis"] == ""

    def test_session_fields_from_ficha(self, temp_data_dir):
        """Carga campos de sesión desde ficha/sesiones.json con nombres exactos"""
        rut = "22222222-2"
        ficha_dir = temp_data_dir / rut / "ficha"
        ficha_dir.mkdir(parents=True)

        # Crear ficha/sesiones.json con estructura real
        sesiones = {
            "labels": ["DÍA", "FILTRO", "QB", "HEPARINA I", "HEPARINA M",
                        "PESO SECO ESTIMADO", "ANGOR", "HIPOTENSION"],
            "sessions": [
                {
                    "DÍA": "01-02-2026",
                    "FILTRO": "E210",
                    "QB": "300",
                    "HEPARINA I": "25",
                    "HEPARINA M": "50",
                    "PESO SECO ESTIMADO": "73.5",
                    "ANGOR": "NO",
                    "HIPOTENSION": "NO"
                }
            ]
        }
        with open(ficha_dir / "sesiones.json", 'w', encoding='utf-8') as f:
            json.dump(sesiones, f)

        transformer = FormsTransformer(temp_data_dir)
        result = transformer.flatten_patient_data({"run": rut})

        # Campos con nombres exactos de la plantilla
        assert result["FILTRO"] == "E210"
        assert result["QB"] == "300"
        assert result["HEPARINA I"] == "25"
        assert result["HEPARINA M"] == "50"
        assert result["PESO SECO ESTIMADO"] == "73.5"
        assert result["ANGOR"] == "NO"
        assert result["HIPOTENSION"] == "NO"

    def test_complication_fields_from_ficha_sesiones(self, temp_data_dir):
        """Complicaciones vienen de ficha/sesiones.json, no como defaults vacíos"""
        rut = "33333333-3"
        ficha_dir = temp_data_dir / rut / "ficha"
        ficha_dir.mkdir(parents=True)

        sesiones = {
            "labels": ["DÍA", "ANGOR", "CALAMBRES", "HIPOTENSION"],
            "sessions": [
                {"DÍA": "01-02-2026", "ANGOR": "NO", "CALAMBRES": "SI", "HIPOTENSION": "NO"}
            ]
        }
        with open(ficha_dir / "sesiones.json", 'w', encoding='utf-8') as f:
            json.dump(sesiones, f)

        transformer = FormsTransformer(temp_data_dir)
        result = transformer.flatten_patient_data({"run": rut})

        assert result["CALAMBRES"] == "SI"
        assert result["ANGOR"] == "NO"


class TestFormsTransformerFlattenSession:
    """Tests para flatten_session_data()"""

    def test_flatten_session_basic_fields(self, sample_session):
        """Extrae campos basicos de sesion"""
        transformer = FormsTransformer()
        result = transformer.flatten_session_data(sample_session)

        assert result["run"] == "12345678-9"
        assert result["monitor"] == "3"
        assert result["turno"] == "Mañana"

    def test_flatten_session_prescripcion(self):
        """Aplana datos de prescripcion"""
        session = {
            "run": "12345678-9",
            "session_details": {
                "prescripción": {
                    "QB": {"value": "350", "unit": "ml/min"},
                    "QD": {"value": "500", "unit": "ml/min"}
                }
            }
        }

        transformer = FormsTransformer()
        result = transformer.flatten_session_data(session)

        assert "prescripcion_qb" in result
        assert result["prescripcion_qb"] == "350"

    def test_flatten_session_preserves_units(self):
        """Guarda unidades en campo separado"""
        session = {
            "run": "12345678-9",
            "session_details": {
                "pre_dialisis": {
                    "peso": {"value": "72.5", "unit": "kg"}
                }
            }
        }

        transformer = FormsTransformer()
        result = transformer.flatten_session_data(session)

        assert "_unidades" in result
        # Unidades estan en JSON
        assert "kg" in result["_unidades"]

    def test_flatten_session_registro_tratamiento(self, sample_session):
        """Formatea registro de tratamiento como tabla"""
        transformer = FormsTransformer()
        result = transformer.flatten_session_data(sample_session)

        assert "registro_tratamiento_tabla" in result
        assert "Hora" in result["registro_tratamiento_tabla"]
        assert "08:00" in result["registro_tratamiento_tabla"]


class TestFormsTransformerBatch:
    """Tests para operaciones batch"""

    def test_flatten_multiple_patients(self, temp_patient_dir, sample_patients):
        """Aplana multiples pacientes"""
        transformer = FormsTransformer(temp_patient_dir.parent)

        # Solo el primer paciente tiene datos
        patients = [{"run": "12345678-9"}]
        results = transformer.flatten_multiple_patients(patients)

        assert len(results) == 1
        assert "nombres" in results[0]

    def test_flatten_multiple_sessions(self, sample_session):
        """Aplana multiples sesiones"""
        transformer = FormsTransformer()
        sessions = [sample_session, sample_session]

        results = transformer.flatten_multiple_sessions(sessions)

        assert len(results) == 2


class TestFormsTransformerEdgeCases:
    """Tests de casos borde"""

    def test_malformed_json_handled(self, temp_data_dir):
        """Maneja JSON malformado sin crashear"""
        rut = "33333333-3"
        patient_dir = temp_data_dir / rut / "ficha"
        patient_dir.mkdir(parents=True)

        # JSON malformado
        with open(patient_dir / "informacion_general.json", 'w') as f:
            f.write("{ invalid json }")

        transformer = FormsTransformer(temp_data_dir)
        # No debe lanzar excepcion
        result = transformer.flatten_patient_data({"run": rut})
        assert isinstance(result, dict)

    def test_empty_antecedentes_list(self, temp_data_dir):
        """Maneja lista vacia de antecedentes"""
        rut = "44444444-4"
        patient_dir = temp_data_dir / rut / "ficha"
        patient_dir.mkdir(parents=True)

        info = {"antecedentes_morbidos": []}
        with open(patient_dir / "informacion_general.json", 'w') as f:
            json.dump(info, f)

        transformer = FormsTransformer(temp_data_dir)
        result = transformer.flatten_patient_data({"run": rut})

        assert result["antecedentes_morbidos"] == ""
        assert result["antecedentes_morbidos_inline"] == ""

    def test_inactive_medication_not_mapped(self, temp_data_dir):
        """Medicamentos inactivos no se mapean"""
        rut = "55555555-5"
        patient_dir = temp_data_dir / rut / "ficha"
        patient_dir.mkdir(parents=True)

        meds = {
            "medicamentos": [
                {"nombre": "Eritropoyetina", "dosis": "4000", "estado": "INACTIVO"}
            ]
        }
        with open(patient_dir / "tratamiento_farmacológico.json", 'w') as f:
            json.dump(meds, f)

        transformer = FormsTransformer(temp_data_dir)
        result = transformer.flatten_patient_data({"run": rut})

        # farmaco_epo no debe tener valor (medicamento inactivo)
        assert result.get("farmaco_epo", "") == ""

    def test_clean_rut_called(self, temp_data_dir):
        """Limpia RUT antes de buscar directorio"""
        rut_formatted = "12.345.678-9"
        rut_clean = "12345678-9"

        patient_dir = temp_data_dir / rut_clean / "ficha"
        patient_dir.mkdir(parents=True)

        info = {"nombres": "Test"}
        with open(patient_dir / "informacion_general.json", 'w') as f:
            json.dump(info, f)

        transformer = FormsTransformer(temp_data_dir)
        # Usar RUT con formato
        result = transformer.flatten_patient_data({"run": rut_formatted})

        assert result["nombres"] == "Test"
