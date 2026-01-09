"""Sistema de logging unificado"""

import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

from .config import get_config


def get_logger(name: str, verbose: bool = False, log_file: Optional[str] = None) -> logging.Logger:
    """
    Retorna logger configurado con file + console handlers

    Args:
        name: Nombre del logger (usualmente __name__)
        verbose: Si True, console muestra DEBUG, si no solo INFO
        log_file: Nombre personalizado del archivo de log (opcional)

    Returns:
        logging.Logger configurado

    Example:
        logger = get_logger(__name__, verbose=True)
        logger.info("Iniciando proceso")
        logger.debug("Detalle técnico")
    """
    logger = logging.getLogger(name)

    # Si ya tiene handlers, retornar (evita duplicación)
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    # Configuración
    config = get_config()
    config.logs_dir.mkdir(exist_ok=True)

    # File handler - siempre DEBUG
    if log_file is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = f"{name.replace('.', '_')}_{timestamp}.log"

    file_path = config.logs_dir / log_file
    file_handler = logging.FileHandler(file_path, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)

    # Console handler - basado en verbose flag
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG if verbose else logging.INFO)

    # Formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    # Agregar handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.debug(f"Logger configurado: file={file_path}, verbose={verbose}")

    return logger


def setup_root_logger(verbose: bool = False) -> str:
    """
    Configura el logger raíz para toda la aplicación

    Args:
        verbose: Si True, console muestra DEBUG

    Returns:
        Path del archivo de log creado
    """
    config = get_config()
    config.logs_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = config.logs_dir / f"hd_{timestamp}.log"

    # File handler
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG if verbose else logging.INFO)

    # Formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    # Configurar root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    return str(log_file)
