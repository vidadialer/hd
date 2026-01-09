"""Core modules - Funcionalidad compartida crítica"""

from .config import Config, get_config
from .data import DataManager
from .logging_helper import get_logger, setup_root_logger
from .browser import BrowserFactory, create_authenticated_page

__all__ = [
    'Config',
    'get_config',
    'DataManager',
    'get_logger',
    'setup_root_logger',
    'BrowserFactory',
    'create_authenticated_page'
]
