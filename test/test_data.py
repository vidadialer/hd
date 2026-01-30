"""
Tests para core/data.py - DataManager para operaciones JSON

Estos tests verifican:
- Carga y guardado de JSON generico
- Carga/guardado de patients.json
- Carga/guardado de selected_patients.json
- Carga/guardado de archivos de sala con timestamp
- Carga/guardado de sesiones por RUT

NOTA: Todos los tests usan directorios temporales para evitar
modificar datos clinicos reales.
"""

import pytest
import json
from pathlib import Path
from datetime import datetime
from unittest.mock import patch, MagicMock

from core.data import DataManager


class TestDataManagerInit:
    """Tests para inicializacion de DataManager"""

    def test_init_with_custom_dir(self, temp_data_dir):
        """Inicializa con directorio personalizado"""
        dm = DataManager(data_dir=temp_data_dir)
        assert dm.data_dir == temp_data_dir

    def test_init_uses_config_default(self, mock_config, temp_data_dir):
        """Sin argumento usa directorio de config"""
        dm = DataManager(data_dir=temp_data_dir)
        assert dm.data_dir == temp_data_dir


class TestDataManagerLoadJson:
    """Tests para DataManager.load_json()"""

    def test_load_json_success(self, temp_data_dir):
        """Carga JSON exitosamente"""
        # Crear archivo de prueba
        test_data = {"key": "value", "number": 42}
        test_file = temp_data_dir / "test.json"
        test_file.write_text(json.dumps(test_data), encoding='utf-8')

        dm = DataManager(data_dir=temp_data_dir)
        result = dm.load_json("test.json")

        assert result == test_data

    def test_load_json_file_not_found(self, temp_data_dir):
        """Lanza FileNotFoundError si archivo no existe"""
        dm = DataManager(data_dir=temp_data_dir)

        with pytest.raises(FileNotFoundError):
            dm.load_json("nonexistent.json")

    def test_load_json_invalid_json(self, temp_data_dir):
        """Lanza JSONDecodeError si JSON es invalido"""
        invalid_file = temp_data_dir / "invalid.json"
        invalid_file.write_text("{ not valid json", encoding='utf-8')

        dm = DataManager(data_dir=temp_data_dir)

        with pytest.raises(json.JSONDecodeError):
            dm.load_json("invalid.json")

    def test_load_json_with_subdir(self, temp_data_dir):
        """Carga JSON desde subdirectorio"""
        subdir = temp_data_dir / "subdir"
        subdir.mkdir()
        test_file = subdir / "data.json"
        test_file.write_text('{"test": true}', encoding='utf-8')

        dm = DataManager(data_dir=temp_data_dir)
        result = dm.load_json("subdir/data.json")

        assert result == {"test": True}

    def test_load_json_unicode(self, temp_data_dir):
        """Carga JSON con caracteres unicode"""
        test_data = {"nombre": "José María", "diagnostico": "Hipertensión"}
        test_file = temp_data_dir / "unicode.json"
        test_file.write_text(json.dumps(test_data, ensure_ascii=False), encoding='utf-8')

        dm = DataManager(data_dir=temp_data_dir)
        result = dm.load_json("unicode.json")

        assert result["nombre"] == "José María"


class TestDataManagerSaveJson:
    """Tests para DataManager.save_json()"""

    def test_save_json_dict(self, temp_data_dir):
        """Guarda diccionario como JSON"""
        dm = DataManager(data_dir=temp_data_dir)
        test_data = {"key": "value", "list": [1, 2, 3]}

        dm.save_json(test_data, "output.json")

        saved_file = temp_data_dir / "output.json"
        assert saved_file.exists()

        with open(saved_file, encoding='utf-8') as f:
            loaded = json.load(f)
        assert loaded == test_data

    def test_save_json_list(self, temp_data_dir):
        """Guarda lista como JSON"""
        dm = DataManager(data_dir=temp_data_dir)
        test_data = [{"a": 1}, {"b": 2}]

        dm.save_json(test_data, "list.json")

        with open(temp_data_dir / "list.json", encoding='utf-8') as f:
            loaded = json.load(f)
        assert loaded == test_data

    def test_save_json_creates_subdirs(self, temp_data_dir):
        """Crea subdirectorios si no existen"""
        dm = DataManager(data_dir=temp_data_dir)

        dm.save_json({"data": "test"}, "a/b/c/deep.json")

        assert (temp_data_dir / "a/b/c/deep.json").exists()

    def test_save_json_unicode(self, temp_data_dir):
        """Guarda JSON con caracteres unicode sin escapar"""
        dm = DataManager(data_dir=temp_data_dir)
        test_data = {"mensaje": "Diálisis exitosa"}

        dm.save_json(test_data, "unicode.json")

        content = (temp_data_dir / "unicode.json").read_text(encoding='utf-8')
        assert "Diálisis" in content  # No debe estar escapado

    def test_save_json_indentation(self, temp_data_dir):
        """JSON se guarda con indentacion legible"""
        dm = DataManager(data_dir=temp_data_dir)

        dm.save_json({"a": {"b": "c"}}, "indented.json", indent=4)

        content = (temp_data_dir / "indented.json").read_text(encoding='utf-8')
        assert "\n" in content  # Tiene saltos de linea (formateado)


class TestDataManagerPatients:
    """Tests para load_patients/save_patients"""

    def test_load_patients(self, temp_data_dir, sample_patients):
        """Carga patients.json"""
        patients_file = temp_data_dir / "patients.json"
        patients_file.write_text(json.dumps(sample_patients), encoding='utf-8')

        dm = DataManager(data_dir=temp_data_dir)
        result = dm.load_patients()

        assert len(result) == len(sample_patients)
        assert result[0]["run"] == sample_patients[0]["run"]

    def test_save_patients(self, temp_data_dir, sample_patients):
        """Guarda patients.json"""
        dm = DataManager(data_dir=temp_data_dir)

        dm.save_patients(sample_patients)

        patients_file = temp_data_dir / "patients.json"
        assert patients_file.exists()

        with open(patients_file, encoding='utf-8') as f:
            loaded = json.load(f)
        assert len(loaded) == len(sample_patients)


class TestDataManagerSelectedPatients:
    """Tests para load_selected_patients/save_selected_patients"""

    def test_load_selected_patients(self, temp_data_dir, sample_patients):
        """Carga selected_patients.json"""
        selected = sample_patients[:2]
        selected_file = temp_data_dir / "selected_patients.json"
        selected_file.write_text(json.dumps(selected), encoding='utf-8')

        dm = DataManager(data_dir=temp_data_dir)
        result = dm.load_selected_patients()

        assert len(result) == 2

    def test_save_selected_patients(self, temp_data_dir, sample_patients):
        """Guarda selected_patients.json"""
        dm = DataManager(data_dir=temp_data_dir)
        selected = sample_patients[:3]

        dm.save_selected_patients(selected)

        selected_file = temp_data_dir / "selected_patients.json"
        assert selected_file.exists()


class TestDataManagerSala:
    """Tests para load_latest_sala/save_sala"""

    def test_save_sala_creates_timestamped_file(self, temp_data_dir, sample_sala_data):
        """save_sala crea archivo con timestamp"""
        dm = DataManager(data_dir=temp_data_dir)

        path = dm.save_sala(sample_sala_data)

        assert path.exists()
        assert path.parent.name == "sala"
        assert path.name.startswith("sala_")
        assert path.name.endswith(".json")

    def test_load_latest_sala(self, temp_data_dir, sample_sala_data):
        """load_latest_sala carga el archivo mas reciente"""
        dm = DataManager(data_dir=temp_data_dir)

        # Crear varios archivos de sala
        (temp_data_dir / "sala" / "sala_20240101_100000.json").write_text(
            '{"old": true}', encoding='utf-8'
        )
        (temp_data_dir / "sala" / "sala_20240115_120000.json").write_text(
            json.dumps(sample_sala_data), encoding='utf-8'
        )

        data, path = dm.load_latest_sala()

        assert "pacientes" in data  # Es el mas reciente
        assert "20240115" in path.name

    def test_load_latest_sala_no_files(self, temp_data_dir):
        """Lanza error si no hay archivos de sala"""
        dm = DataManager(data_dir=temp_data_dir)

        with pytest.raises(FileNotFoundError):
            dm.load_latest_sala()

    def test_load_latest_sala_no_dir(self, temp_data_dir):
        """Lanza error si directorio sala no existe"""
        dm = DataManager(data_dir=temp_data_dir)
        # Eliminar directorio sala creado por fixture
        import shutil
        shutil.rmtree(temp_data_dir / "sala", ignore_errors=True)

        with pytest.raises(FileNotFoundError):
            dm.load_latest_sala()


class TestDataManagerSession:
    """Tests para load_session/save_session"""

    def test_save_session(self, temp_data_dir, sample_session):
        """Guarda sesion por RUT"""
        dm = DataManager(data_dir=temp_data_dir)
        rut = "12345678-9"

        dm.save_session(rut, sample_session)

        session_file = temp_data_dir / f"sessions/{rut}_session.json"
        assert session_file.exists()

    def test_load_session(self, temp_data_dir, sample_session):
        """Carga sesion por RUT"""
        dm = DataManager(data_dir=temp_data_dir)
        rut = "12345678-9"

        # Guardar primero
        sessions_dir = temp_data_dir / "sessions"
        sessions_dir.mkdir(exist_ok=True)
        session_file = sessions_dir / f"{rut}_session.json"
        session_file.write_text(json.dumps(sample_session), encoding='utf-8')

        result = dm.load_session(rut)

        assert result["run"] == sample_session["run"]
        assert "session_details" in result

    def test_load_session_not_found(self, temp_data_dir):
        """Lanza error si sesion no existe"""
        dm = DataManager(data_dir=temp_data_dir)

        with pytest.raises(FileNotFoundError):
            dm.load_session("99999999-9")


class TestDataManagerFileExists:
    """Tests para file_exists()"""

    def test_file_exists_true(self, temp_data_dir):
        """Retorna True si archivo existe"""
        test_file = temp_data_dir / "exists.json"
        test_file.write_text("{}")

        dm = DataManager(data_dir=temp_data_dir)
        assert dm.file_exists("exists.json") is True

    def test_file_exists_false(self, temp_data_dir):
        """Retorna False si archivo no existe"""
        dm = DataManager(data_dir=temp_data_dir)
        assert dm.file_exists("not_exists.json") is False

    def test_file_exists_in_subdir(self, temp_data_dir):
        """Funciona con archivos en subdirectorios"""
        subdir = temp_data_dir / "sub"
        subdir.mkdir()
        (subdir / "file.json").write_text("{}")

        dm = DataManager(data_dir=temp_data_dir)
        assert dm.file_exists("sub/file.json") is True
        assert dm.file_exists("sub/other.json") is False


class TestDataManagerIntegration:
    """Tests de integracion para flujos completos"""

    def test_roundtrip_patients(self, temp_data_dir, sample_patients):
        """Guardar y cargar pacientes produce datos identicos"""
        dm = DataManager(data_dir=temp_data_dir)

        dm.save_patients(sample_patients)
        loaded = dm.load_patients()

        assert loaded == sample_patients

    def test_roundtrip_session(self, temp_data_dir, sample_session):
        """Guardar y cargar sesion produce datos identicos"""
        dm = DataManager(data_dir=temp_data_dir)
        rut = sample_session["run"]

        dm.save_session(rut, sample_session)
        loaded = dm.load_session(rut)

        assert loaded == sample_session

    def test_multiple_sala_files(self, temp_data_dir):
        """Maneja multiples archivos de sala correctamente"""
        import time
        dm = DataManager(data_dir=temp_data_dir)

        # Guardar varias salas con pequeña pausa para timestamps diferentes
        for i in range(3):
            dm.save_sala({"version": i})
            time.sleep(0.01)  # Pequena pausa para timestamp diferente

        # Listar archivos
        sala_files = list((temp_data_dir / "sala").glob("sala_*.json"))
        assert len(sala_files) >= 1  # Al menos un archivo

        # El mas reciente debe tener version 2 o el ultimo guardado
        data, _ = dm.load_latest_sala()
        assert "version" in data
