"""DataManager - Carga/guardado JSON centralizado"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging

from .config import get_config


class DataManager:
    """Gestiona lectura/escritura de JSONs de pacientes, sesiones, sala, etc."""

    def __init__(self, data_dir: Optional[Path] = None):
        config = get_config()
        self.data_dir = data_dir or config.data_dir
        self.logger = logging.getLogger(__name__)

    def load_json(self, filename: str) -> Any:
        """
        Carga JSON genérico desde data_dir

        Args:
            filename: Nombre del archivo (ej: "patients.json", "sala/sala_latest.json")

        Returns:
            Dict o List con contenido del JSON

        Raises:
            FileNotFoundError: Si el archivo no existe
            json.JSONDecodeError: Si el JSON es inválido
        """
        path = self.data_dir / filename

        if not path.exists():
            raise FileNotFoundError(f"JSON no encontrado: {path}")

        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            self.logger.error(f"Error parseando JSON {path}: {e}")
            raise

    def save_json(self, data: Any, filename: str, indent: int = 2) -> None:
        """
        Guarda JSON con formato legible

        Args:
            data: Dict o List a guardar
            filename: Nombre del archivo (crea subdirectorios si es necesario)
            indent: Nivel de indentación (default: 2)
        """
        path = self.data_dir / filename
        path.parent.mkdir(parents=True, exist_ok=True)

        try:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=indent)
            self.logger.debug(f"JSON guardado: {path}")
        except Exception as e:
            self.logger.error(f"Error guardando JSON {path}: {e}")
            raise

    # ========================================================================
    # Métodos convenientes para archivos específicos
    # ========================================================================

    def load_patients(self) -> List[Dict]:
        """Carga patients.json"""
        return self.load_json("patients.json")

    def save_patients(self, patients: List[Dict]) -> None:
        """Guarda patients.json"""
        self.save_json(patients, "patients.json")

    def load_selected_patients(self) -> List[Dict]:
        """Carga selected_patients.json"""
        return self.load_json("selected_patients.json")

    def save_selected_patients(self, patients: List[Dict]) -> None:
        """Guarda selected_patients.json"""
        self.save_json(patients, "selected_patients.json")

    def load_latest_sala(self) -> tuple[Dict, Path]:
        """
        Carga el archivo sala más reciente (sala_YYYYMMDD_HHMMSS.json)

        Returns:
            tuple: (datos_sala, path_archivo)

        Raises:
            FileNotFoundError: Si no hay archivos de sala
        """
        sala_dir = self.data_dir / "sala"

        if not sala_dir.exists():
            raise FileNotFoundError(f"Directorio sala no encontrado: {sala_dir}")

        # Buscar archivos sala_*.json y ordenar por nombre (timestamp)
        sala_files = sorted(sala_dir.glob("sala_*.json"), reverse=True)

        if not sala_files:
            raise FileNotFoundError(f"No se encontraron archivos sala_*.json en {sala_dir}")

        latest_file = sala_files[0]
        self.logger.info(f"Cargando sala más reciente: {latest_file.name}")

        with open(latest_file, 'r', encoding='utf-8') as f:
            return json.load(f), latest_file

    def save_sala(self, data: Dict) -> Path:
        """
        Guarda datos de sala con timestamp

        Returns:
            Path del archivo guardado
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"sala/sala_{timestamp}.json"
        self.save_json(data, filename)
        return self.data_dir / filename

    def load_session(self, rut: str) -> Dict:
        """
        Carga datos de sesión de un paciente

        Args:
            rut: RUT del paciente (limpio, sin puntos)

        Returns:
            Dict con datos de sesión
        """
        return self.load_json(f"sessions/{rut}_session.json")

    def save_session(self, rut: str, data: Dict) -> None:
        """Guarda datos de sesión de un paciente"""
        self.save_json(data, f"sessions/{rut}_session.json")

    def file_exists(self, filename: str) -> bool:
        """Verifica si un archivo JSON existe"""
        return (self.data_dir / filename).exists()
