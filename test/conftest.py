"""
Fixtures compartidos para los tests de HD VidaDial.

Todos los tests usan mocks y datos de prueba para evitar
modificar registros clinicos reales.
"""

import pytest
import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch
from typing import Dict, List


# ============================================================================
# DATOS DE PRUEBA - Pacientes ficticios para testing
# ============================================================================

@pytest.fixture
def sample_patients() -> List[Dict]:
    """Lista de pacientes ficticios para testing"""
    return [
        {
            "run": "12345678-9",
            "nombres": "Juan Carlos",
            "apellidos": "Perez Lopez",
            "monitor": 3,
            "secuencia": "LMV",
            "turno": "Mañana",
            "estado": "ACTIVO",
            "ficha_url": "/ficha/12345678-9",
            "tag": "#juancarlos_12345678"
        },
        {
            "run": "98765432-1",
            "nombres": "Maria Isabel",
            "apellidos": "Gonzalez Soto",
            "monitor": 8,
            "secuencia": "MJS",
            "turno": "Medio día",
            "estado": "ACTIVO",
            "ficha_url": "/ficha/98765432-1",
            "tag": "#mariaisabel_98765432"
        },
        {
            "run": "11111111-1",
            "nombres": "Pedro Antonio",
            "apellidos": "Silva Martinez",
            "monitor": 15,
            "secuencia": "LMV",
            "turno": "Tarde",
            "estado": "ACTIVO",
            "ficha_url": "/ficha/11111111-1",
            "tag": "#pedroantonio_11111111"
        },
        {
            "run": "22222222-2",
            "nombres": "Ana Rosa",
            "apellidos": "Muñoz Vera",
            "monitor": 20,
            "secuencia": "MJS",
            "turno": "Mañana",
            "estado": "INACTIVO",
            "ficha_url": "/ficha/22222222-2",
            "tag": "#anarosa_22222222"
        },
        {
            "run": "33333333-3",
            "nombres": "Carlos Alberto",
            "apellidos": "Rodriguez Fernandez",
            "monitor": 1,
            "secuencia": "LMV",
            "turno": "Mañana",
            "estado": "ACTIVO",
            "ficha_url": "/ficha/33333333-3",
            "tag": "#carlosalberto_33333333"
        },
    ]


@pytest.fixture
def sample_session() -> Dict:
    """Datos de sesion de dialisis ficticia"""
    return {
        "run": "12345678-9",
        "nombres": "Juan Carlos",
        "apellidos": "Perez Lopez",
        "monitor": 3,
        "turno": "Mañana",
        "secuencia": "LMV",
        "estado": "ACTIVO",
        "ficha_id": "HD-001",
        "session_details": {
            "fields": {
                "Fecha": "2024-01-15",
                "Estado": "En curso"
            },
            "informacion_general": {
                "FILTRO": {"value": "FX80", "unit": ""},
                "QT": {"value": "04:00", "unit": "hrs"},
                "QB": {"value": "350", "unit": "ml/min"},
                "QD": {"value": "500", "unit": "ml/min"},
                "HEPARINA DE INICIO": {"value": "3000", "unit": "UI"},
                "HEPARINA DE MANTENCIÓN": {"value": "1000", "unit": "UI/hr"}
            },
            "peso_signos_vitales": {
                "pesos": {
                    "PESO SECO ESTIMADO": {"value": "70.0", "unit": "kg"},
                    "PESO DE INGRESO": {"value": "72.5", "unit": "kg"},
                    "PESO DE INGRESO REAL": {"value": "72.0", "unit": "kg"},
                    "PESO DE EGRESO": {"value": "70.2", "unit": "kg"},
                    "PESO DE EGRESO REAL": {"value": "70.0", "unit": "kg"},
                    "PESO DIÁLISIS ANTERIOR": {"value": "70.1", "unit": "kg"},
                    "INCREMENTO DE PESO (+)": {"value": "1.9", "unit": "kg"}
                },
                "signos_vitales": {
                    "P/A INGRESO": {"value": "140/90", "unit": "mmHg"},
                    "PULSO INGRESO": {"value": "78", "unit": "lpm"},
                    "TEMPERATURA INGRESO": {"value": "36.5", "unit": "°C"},
                    "P/A EGRESO": {"value": "130/80", "unit": "mmHg"},
                    "PULSO EGRESO": {"value": "72", "unit": "lpm"},
                    "TEMPERATURA EGRESO": {"value": "36.4", "unit": "°C"}
                }
            },
            "registro_tratamiento": [
                {"hora": "08:00", "presion": "140/90", "uf": "0", "qb": "350", "qd": "500"},
                {"hora": "09:00", "presion": "135/85", "uf": "500", "qb": "350", "qd": "500"},
                {"hora": "10:00", "presion": "130/80", "uf": "1000", "qb": "350", "qd": "500"},
                {"hora": "11:00", "presion": "128/78", "uf": "1500", "qb": "350", "qd": "500"}
            ],
            "visita_medica": "Paciente estable, tolera bien la sesion.",
            "visita_enfermeria": "Sin complicaciones.",
            "informacion_final": {
                "SUERO RESIDUAL": {"value": "50", "unit": "ml"},
                "INGRESO ORAL": {"value": "200", "unit": "ml"},
                "INGRESO PARENTERAL": {"value": "100", "unit": "ml"}
            },
            "reacciones_adversas": []
        }
    }


@pytest.fixture
def sample_sala_data() -> Dict:
    """Datos de distribucion de sala ficticios"""
    return {
        "fecha": "2024-01-15",
        "turno": "Mañana",
        "pacientes": [
            {
                "monitor": 1,
                "run": "33333333-3",
                "nombre": "Carlos Alberto Rodriguez",
                "peso_seco": "70.0",
                "peso_ingreso": "72.5"
            },
            {
                "monitor": 3,
                "run": "12345678-9",
                "nombre": "Juan Carlos Perez",
                "peso_seco": "70.0",
                "peso_ingreso": "72.0"
            }
        ]
    }


@pytest.fixture
def sample_examenes_data() -> Dict:
    """Datos de examenes de laboratorio ficticios"""
    return {
        "exams_by_year_month": {
            "2024": {
                "ene": [
                    {"exam": "Hemoglobina", "value": "11.5", "unit": "g/dL"},
                    {"exam": "Creatinina", "value": "8.5", "unit": "mg/dL"},
                    {"exam": "BUN Pre", "value": "65", "unit": "mg/dL"},
                    {"exam": "BUN Post", "value": "25", "unit": "mg/dL"},
                    {"exam": "Potasio", "value": "5.2", "unit": "mEq/L"},
                    {"exam": "Calcio", "value": "9.0", "unit": "mg/dL"},
                    {"exam": "Fósforo", "value": "5.5", "unit": "mg/dL"}
                ],
                "dic": [
                    {"exam": "Hemoglobina", "value": "11.2", "unit": "g/dL"},
                    {"exam": "Creatinina", "value": "8.8", "unit": "mg/dL"}
                ]
            },
            "2023": {
                "dic": [
                    {"exam": "Hemoglobina", "value": "10.8", "unit": "g/dL"}
                ]
            }
        }
    }


@pytest.fixture
def sample_informacion_general() -> Dict:
    """Datos de informacion general de ficha"""
    return {
        "nombres": "Juan Carlos",
        "apellidos": "Perez Lopez",
        "rut": "12.345.678-9",
        "fecha_nacimiento": "1960-05-15",
        "edad": "63 años",
        "sexo": "Masculino",
        "prevision": "FONASA",
        "dias_dialisis": "Lunes - Miercoles - Viernes",
        "turno": "Mañana",
        "antecedentes_morbidos": ["Diabetes Mellitus 2", "Hipertension Arterial", "ERC G5"],
        "ficha_id": "HD-001"
    }


@pytest.fixture
def sample_acceso_vascular() -> Dict:
    """Datos de acceso vascular"""
    return {
        "rows": [
            ["FAV", "2023-01-01", "FUNCIONANTE", "Brazo izquierdo", "EN USO", ""]
        ]
    }


@pytest.fixture
def sample_tratamiento_farmacologico() -> Dict:
    """Datos de tratamiento farmacologico"""
    return {
        "medicamentos": [
            {"nombre": "Eritropoyetina 4000 UI", "dosis": "3 veces/sem", "estado": "ACTIVO"},
            {"nombre": "Venofer 100mg", "dosis": "1 vez/sem", "estado": "ACTIVO"},
            {"nombre": "Rocaltrol 0.25mcg", "dosis": "Diario", "estado": "ACTIVO"},
            {"nombre": "Omeprazol 20mg", "dosis": "Diario", "estado": "INACTIVO"}
        ]
    }


# ============================================================================
# FIXTURES DE DIRECTORIO TEMPORAL
# ============================================================================

@pytest.fixture
def temp_data_dir(tmp_path):
    """Crea estructura de directorios temporal para tests"""
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    # Crear subdirectorios
    (data_dir / "sala").mkdir()
    (data_dir / "sessions").mkdir()

    return data_dir


@pytest.fixture
def temp_patient_dir(temp_data_dir, sample_informacion_general, sample_acceso_vascular,
                     sample_tratamiento_farmacologico, sample_examenes_data):
    """Crea directorio de paciente con datos ficticios"""
    rut = "12345678-9"
    patient_dir = temp_data_dir / rut / "ficha"
    patient_dir.mkdir(parents=True)

    # Guardar archivos JSON
    with open(patient_dir / "informacion_general.json", 'w', encoding='utf-8') as f:
        json.dump(sample_informacion_general, f, ensure_ascii=False)

    with open(patient_dir / "acceso_vascular.json", 'w', encoding='utf-8') as f:
        json.dump(sample_acceso_vascular, f, ensure_ascii=False)

    with open(patient_dir / "tratamiento_farmacológico.json", 'w', encoding='utf-8') as f:
        json.dump(sample_tratamiento_farmacologico, f, ensure_ascii=False)

    with open(patient_dir / "examenes.json", 'w', encoding='utf-8') as f:
        json.dump(sample_examenes_data, f, ensure_ascii=False)

    return patient_dir.parent


# ============================================================================
# FIXTURES DE MOCKS
# ============================================================================

@pytest.fixture
def mock_playwright():
    """Mock de Playwright para evitar interaccion con browser real"""
    with patch('playwright.sync_api.sync_playwright') as mock:
        mock_browser = MagicMock()
        mock_context = MagicMock()
        mock_page = MagicMock()

        mock.return_value.__enter__.return_value.chromium.launch.return_value = mock_browser
        mock_browser.new_context.return_value = mock_context
        mock_context.new_page.return_value = mock_page

        yield {
            'playwright': mock,
            'browser': mock_browser,
            'context': mock_context,
            'page': mock_page
        }


@pytest.fixture
def mock_config(temp_data_dir):
    """Mock de configuracion usando directorio temporal"""
    with patch('core.config.get_config') as mock:
        config = MagicMock()
        config.data_dir = temp_data_dir
        config.base_dir = temp_data_dir.parent
        config.state_file = temp_data_dir.parent / "state.json"
        config.documents_dir = temp_data_dir.parent / "documents"
        config.logs_dir = temp_data_dir.parent / "logs"
        config.templates_dir = temp_data_dir.parent / "templates"
        config.base_url = "https://vidadial.app"
        mock.return_value = config
        yield config


# ============================================================================
# FIXTURES DE ARCHIVOS CSV/EXCEL DE PRUEBA
# ============================================================================

@pytest.fixture
def sample_examenes_csv(tmp_path) -> Path:
    """Crea archivo CSV de examenes de prueba"""
    csv_content = """RUT,FILTRO,PSE,QT,QB,AV,BUN_PRE,BUN_POST,HB,AST/GOT,ALT/GPT,FA,CREATININA,CALCIO,FÓSFORO,CA x P,BICARBONATO,K,ALBÚMINA,FERRITINA,%SAT,PTHI,EQUI. KT/V,PRU,EPO,VENOFER,ROCALTROL,CINACALCET,PHOSLO,CALCIO1
12.345.678-9,FX80,70.0,04:00:00,350,FAV,65,25,11.5,15,18,85,8.5,9.0,5.5,49.5,22,5.2,3.8,450,28,180,1.4,72,4000,100,0.25,0,0,0
98.765.432-1,FX60,65.0,03:30:00,300,CVC,70,30,10.8,20,22,90,9.2,8.8,6.0,52.8,20,5.5,3.5,380,25,220,1.2,68,6000,200,0.5,30,2,500
"""
    csv_file = tmp_path / "examenes_enero.csv"
    csv_file.write_text(csv_content, encoding='utf-8-sig')
    return csv_file


# ============================================================================
# HELPERS
# ============================================================================

def assert_no_real_data_modified():
    """Helper para verificar que no se modificaron datos reales"""
    # Este helper se puede usar en tests para verificar que
    # los tests no modificaron archivos fuera del directorio temporal
    pass
