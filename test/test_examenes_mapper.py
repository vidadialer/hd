"""
Tests para utils/examenes_mapper.py - Mapeo de examenes CSV/Excel a formulario web

Estos tests verifican:
- Carga de archivos CSV y Excel
- Mapeo de columnas a inputs del formulario
- Busqueda de pacientes por RUT
- Formato especial de tiempo QT
- Manejo de valores vacios/NaN

NOTA: Usa archivos CSV temporales para evitar dependencias externas.
"""

import pytest
import pandas as pd
from pathlib import Path
from unittest.mock import patch, MagicMock

from utils.examenes_mapper import ExamenesMapper


class TestExamenesMapperInit:
    """Tests para inicializacion de ExamenesMapper"""

    def test_init_csv_file(self, sample_examenes_csv):
        """Inicializa con archivo CSV"""
        mapper = ExamenesMapper(sample_examenes_csv)
        assert mapper.df is not None
        assert len(mapper.df) == 2

    def test_init_file_not_found(self, tmp_path):
        """Lanza FileNotFoundError si archivo no existe"""
        with pytest.raises(FileNotFoundError):
            ExamenesMapper(tmp_path / "noexiste.csv")

    def test_init_unsupported_format(self, tmp_path):
        """Lanza ValueError para formato no soportado"""
        txt_file = tmp_path / "data.txt"
        txt_file.write_text("data")

        with pytest.raises(ValueError) as exc_info:
            ExamenesMapper(txt_file)
        assert "no soportado" in str(exc_info.value).lower()

    def test_init_cleans_column_names(self, tmp_path):
        """Limpia espacios en nombres de columnas"""
        csv_content = """RUT , FILTRO ,  PSE
12345678-9,FX80,70.0"""
        csv_file = tmp_path / "spaces.csv"
        csv_file.write_text(csv_content, encoding='utf-8')

        mapper = ExamenesMapper(csv_file)
        # Columnas deben estar sin espacios al inicio/final
        assert "RUT" in mapper.df.columns
        assert "FILTRO" in mapper.df.columns
        assert "PSE" in mapper.df.columns

    def test_init_creates_rut_limpio_column(self, sample_examenes_csv):
        """Crea columna RUT_LIMPIO para busquedas"""
        mapper = ExamenesMapper(sample_examenes_csv)
        assert "RUT_LIMPIO" in mapper.df.columns


class TestExamenesMapperGetPatientData:
    """Tests para get_patient_data()"""

    def test_get_patient_data_found(self, sample_examenes_csv):
        """Retorna datos mapeados para RUT existente"""
        mapper = ExamenesMapper(sample_examenes_csv)
        data = mapper.get_patient_data("12.345.678-9")

        assert data is not None
        assert "input_1" in data  # FILTRO
        assert data["input_1"] == "FX80"
        assert "input_2" in data  # PSE
        assert data["input_2"] == "70.0"

    def test_get_patient_data_not_found(self, sample_examenes_csv):
        """Retorna None para RUT inexistente"""
        mapper = ExamenesMapper(sample_examenes_csv)
        data = mapper.get_patient_data("00000000-0")

        assert data is None

    def test_get_patient_data_rut_formats(self, sample_examenes_csv):
        """Acepta RUT en diferentes formatos"""
        mapper = ExamenesMapper(sample_examenes_csv)

        # Con puntos
        data1 = mapper.get_patient_data("12.345.678-9")
        # Sin puntos
        data2 = mapper.get_patient_data("12345678-9")

        assert data1 is not None
        assert data2 is not None
        assert data1 == data2

    def test_get_patient_data_qt_format(self, sample_examenes_csv):
        """QT se formatea de hh:mm:ss a hh:mm"""
        mapper = ExamenesMapper(sample_examenes_csv)
        data = mapper.get_patient_data("12345678-9")

        # QT original es "04:00:00", debe ser "04:00"
        assert data["input_3"] == "04:00"

    def test_get_patient_data_empty_values_excluded(self, tmp_path):
        """Valores vacios no se incluyen en resultado"""
        csv_content = """RUT,FILTRO,PSE,QT
12345678-9,FX80,,04:00:00"""
        csv_file = tmp_path / "partial.csv"
        csv_file.write_text(csv_content, encoding='utf-8')

        mapper = ExamenesMapper(csv_file)
        data = mapper.get_patient_data("12345678-9")

        assert "input_1" in data  # FILTRO tiene valor
        assert "input_2" not in data  # PSE vacio, no incluido
        assert "input_3" in data  # QT tiene valor

    def test_get_patient_data_nan_handling(self, tmp_path):
        """Maneja valores NaN de pandas"""
        csv_content = """RUT,FILTRO,PSE,QT,QB
12345678-9,FX80,70.0,,350"""
        csv_file = tmp_path / "nan.csv"
        csv_file.write_text(csv_content, encoding='utf-8')

        mapper = ExamenesMapper(csv_file)
        data = mapper.get_patient_data("12345678-9")

        # QT es NaN (vacio), no debe estar
        assert "input_3" not in data
        # QB tiene valor
        assert "input_4" in data


class TestExamenesMapperGetAllRuts:
    """Tests para get_all_patients_ruts()"""

    def test_get_all_ruts(self, sample_examenes_csv):
        """Retorna lista de todos los RUTs"""
        mapper = ExamenesMapper(sample_examenes_csv)
        ruts = mapper.get_all_patients_ruts()

        assert len(ruts) == 2
        assert "12345678-9" in ruts
        assert "98765432-1" in ruts

    def test_get_all_ruts_cleaned(self, tmp_path):
        """RUTs estan en formato limpio"""
        csv_content = """RUT,FILTRO
12.345.678-9,FX80
98.765.432-1,FX60"""
        csv_file = tmp_path / "formatted.csv"
        csv_file.write_text(csv_content, encoding='utf-8')

        mapper = ExamenesMapper(csv_file)
        ruts = mapper.get_all_patients_ruts()

        # Sin puntos
        for rut in ruts:
            assert "." not in rut


class TestExamenesMapperGetPatientCount:
    """Tests para get_patient_count()"""

    def test_get_patient_count(self, sample_examenes_csv):
        """Retorna numero total de pacientes"""
        mapper = ExamenesMapper(sample_examenes_csv)
        count = mapper.get_patient_count()

        assert count == 2

    def test_get_patient_count_empty(self, tmp_path):
        """Retorna 0 para archivo sin datos"""
        csv_content = """RUT,FILTRO,PSE"""
        csv_file = tmp_path / "empty.csv"
        csv_file.write_text(csv_content, encoding='utf-8')

        mapper = ExamenesMapper(csv_file)
        count = mapper.get_patient_count()

        assert count == 0


class TestExamenesMapperColumnMapping:
    """Tests para verificar mapeo de columnas"""

    def test_column_mapping_completeness(self):
        """Verifica que el mapeo tiene todas las columnas esperadas"""
        expected_columns = [
            'FILTRO', 'PSE', 'QT', 'QB', 'AV',
            'BUN_PRE', 'BUN_POST', 'HB',
            'AST/GOT', 'ALT/GPT', 'FA',
            'CREATININA', 'CALCIO', 'FÓSFORO', 'CA x P',
            'BICARBONATO', 'K', 'ALBÚMINA',
            'FERRITINA', '%SAT', 'PTHI',
            'EQUI. KT/V', 'PRU',
            'EPO', 'VENOFER', 'ROCALTROL', 'CINACALCET', 'PHOSLO', 'CALCIO1'
        ]

        for col in expected_columns:
            assert col in ExamenesMapper.COLUMN_MAPPING

    def test_column_mapping_input_range(self):
        """Verifica que los inputs estan en rango 1-36"""
        for col, input_name in ExamenesMapper.COLUMN_MAPPING.items():
            assert input_name.startswith("input_")
            num = int(input_name.replace("input_", ""))
            assert 1 <= num <= 36, f"{col} mapeado a {input_name} fuera de rango"

    def test_specific_mappings(self):
        """Verifica mapeos especificos importantes"""
        mapping = ExamenesMapper.COLUMN_MAPPING

        assert mapping['FILTRO'] == 'input_1'
        assert mapping['PSE'] == 'input_2'
        assert mapping['QT'] == 'input_3'
        assert mapping['QB'] == 'input_4'
        assert mapping['HB'] == 'input_8'
        assert mapping['K'] == 'input_20'
        assert mapping['EPO'] == 'input_31'


class TestExamenesMapperEdgeCases:
    """Tests de casos borde"""

    def test_duplicate_rut_uses_first(self, tmp_path):
        """Si hay RUTs duplicados, usa el primero"""
        csv_content = """RUT,FILTRO
12345678-9,FX80
12345678-9,FX60"""
        csv_file = tmp_path / "dup.csv"
        csv_file.write_text(csv_content, encoding='utf-8')

        mapper = ExamenesMapper(csv_file)
        data = mapper.get_patient_data("12345678-9")

        assert data["input_1"] == "FX80"  # Primer valor

    def test_whitespace_values_trimmed(self, tmp_path):
        """Valores con espacios se recortan"""
        csv_content = """RUT,FILTRO,PSE
12345678-9, FX80 , 70.0 """
        csv_file = tmp_path / "spaces.csv"
        csv_file.write_text(csv_content, encoding='utf-8')

        mapper = ExamenesMapper(csv_file)
        data = mapper.get_patient_data("12345678-9")

        assert data["input_1"] == "FX80"
        assert data["input_2"] == "70.0"

    def test_qt_partial_time_format(self, tmp_path):
        """QT con formato parcial se maneja"""
        csv_content = """RUT,QT
12345678-9,4:30"""
        csv_file = tmp_path / "partial_time.csv"
        csv_file.write_text(csv_content, encoding='utf-8')

        mapper = ExamenesMapper(csv_file)
        data = mapper.get_patient_data("12345678-9")

        assert data["input_3"] == "4:30"

    def test_numeric_values_as_strings(self, tmp_path):
        """Valores numericos se convierten a string"""
        csv_content = """RUT,PSE,QB
12345678-9,70,350"""
        csv_file = tmp_path / "numeric.csv"
        csv_file.write_text(csv_content, encoding='utf-8')

        mapper = ExamenesMapper(csv_file)
        data = mapper.get_patient_data("12345678-9")

        assert isinstance(data["input_2"], str)
        assert isinstance(data["input_4"], str)


class TestExamenesMapperExcelSupport:
    """Tests para soporte de Excel (mockeados)"""

    def test_excel_suffix_detected(self, tmp_path):
        """Detecta extension .xlsx"""
        # No podemos crear Excel real sin openpyxl instalado
        # Pero podemos verificar que el codigo intenta cargar Excel

        xlsx_file = tmp_path / "test.xlsx"
        xlsx_file.write_bytes(b"fake excel")  # No es Excel real

        with pytest.raises(Exception):  # Fallara al parsear
            ExamenesMapper(xlsx_file)

    def test_xls_suffix_detected(self, tmp_path):
        """Detecta extension .xls"""
        xls_file = tmp_path / "test.xls"
        xls_file.write_bytes(b"fake excel")

        with pytest.raises(Exception):
            ExamenesMapper(xls_file)
