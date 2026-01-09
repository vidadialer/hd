"""Configuración consolidada del sistema"""

from pathlib import Path
import os
from dotenv import load_dotenv


class Config:
    """Configuración centralizada del sistema HD VidaDial"""

    def __init__(self):
        # Cargar .env desde raíz del proyecto (un nivel arriba de hd/)
        env_path = Path(__file__).parent.parent.parent / ".env"
        if env_path.exists():
            load_dotenv(env_path)

        # Paths base
        self.base_dir = Path(__file__).parent.parent.parent
        self.hd_dir = Path(__file__).parent.parent

        # Paths de datos (fuera de hd/, compartidos)
        self.data_dir = self.base_dir / "data"
        self.state_file = self.base_dir / "state.json"
        self.documents_dir = self.base_dir / "documents"
        self.logs_dir = self.base_dir / "logs"

        # Paths de assets (dentro de hd/, independiente)
        self.templates_dir = self.hd_dir / "assets" / "templates"

        # URLs
        self.base_url = "https://vidadial.app"

        # API Keys
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")

    def ensure_directories(self):
        """Crea directorios necesarios si no existen"""
        self.data_dir.mkdir(exist_ok=True)
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        self.documents_dir.mkdir(exist_ok=True)
        self.logs_dir.mkdir(exist_ok=True)


# Instancia global de configuración (singleton pattern)
_config_instance = None


def get_config() -> Config:
    """Retorna la instancia singleton de Config"""
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
    return _config_instance
