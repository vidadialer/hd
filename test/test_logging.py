"""
Tests para core/logging_helper.py - Sistema de logging

Estos tests verifican:
- Creacion de loggers con get_logger()
- Configuracion de root logger con setup_root_logger()
- Handlers de archivo y consola
- Niveles de log segun verbose flag
"""

import pytest
import logging
from pathlib import Path
from unittest.mock import patch, MagicMock


class TestGetLogger:
    """Tests para get_logger()"""

    def test_get_logger_returns_logger(self, mock_config, tmp_path):
        """get_logger retorna instancia de Logger"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger = get_logger("test_module")

        assert isinstance(logger, logging.Logger)

    def test_get_logger_creates_file_handler(self, mock_config, tmp_path):
        """get_logger crea handler de archivo"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        # Usar nombre unico para evitar colision con otros tests
        logger = get_logger("test_file_handler_unique")

        file_handlers = [h for h in logger.handlers if isinstance(h, logging.FileHandler)]
        assert len(file_handlers) >= 1

    def test_get_logger_creates_console_handler(self, mock_config, tmp_path):
        """get_logger crea handler de consola"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger = get_logger("test_console_handler_unique")

        stream_handlers = [h for h in logger.handlers if isinstance(h, logging.StreamHandler)
                          and not isinstance(h, logging.FileHandler)]
        assert len(stream_handlers) >= 1

    def test_get_logger_verbose_sets_debug(self, mock_config, tmp_path):
        """verbose=True pone consola en DEBUG"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger = get_logger("test_verbose_unique", verbose=True)

        stream_handlers = [h for h in logger.handlers
                          if isinstance(h, logging.StreamHandler)
                          and not isinstance(h, logging.FileHandler)]

        for handler in stream_handlers:
            assert handler.level == logging.DEBUG

    def test_get_logger_non_verbose_sets_info(self, mock_config, tmp_path):
        """verbose=False pone consola en INFO"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger = get_logger("test_nonverbose_unique", verbose=False)

        stream_handlers = [h for h in logger.handlers
                          if isinstance(h, logging.StreamHandler)
                          and not isinstance(h, logging.FileHandler)]

        for handler in stream_handlers:
            assert handler.level == logging.INFO

    def test_get_logger_creates_log_file(self, mock_config, tmp_path):
        """get_logger crea archivo de log"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger = get_logger("test_creates_file")
        logger.info("Test message")

        log_files = list(mock_config.logs_dir.glob("*.log"))
        assert len(log_files) >= 1

    def test_get_logger_custom_log_file(self, mock_config, tmp_path):
        """get_logger acepta nombre de archivo personalizado"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger = get_logger("test_custom", log_file="custom_name.log")
        logger.info("Test")

        assert (mock_config.logs_dir / "custom_name.log").exists()

    def test_get_logger_idempotent(self, mock_config, tmp_path):
        """Llamar get_logger multiples veces no duplica handlers"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger1 = get_logger("test_idempotent")
        handlers_count1 = len(logger1.handlers)

        logger2 = get_logger("test_idempotent")
        handlers_count2 = len(logger2.handlers)

        assert handlers_count1 == handlers_count2

    def test_get_logger_same_instance(self, mock_config, tmp_path):
        """get_logger retorna el mismo logger para el mismo nombre"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger1 = get_logger("test_same_instance")
        logger2 = get_logger("test_same_instance")

        assert logger1 is logger2


class TestSetupRootLogger:
    """Tests para setup_root_logger()"""

    def test_setup_root_logger_returns_path(self, mock_config, tmp_path):
        """setup_root_logger retorna path del archivo de log"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        # Limpiar root logger primero
        root = logging.getLogger()
        for handler in root.handlers[:]:
            root.removeHandler(handler)

        from core.logging_helper import setup_root_logger

        log_path = setup_root_logger()

        assert isinstance(log_path, str)
        assert "hd_" in log_path
        assert ".log" in log_path

    def test_setup_root_logger_creates_file(self, mock_config, tmp_path):
        """setup_root_logger crea archivo de log"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        root = logging.getLogger()
        for handler in root.handlers[:]:
            root.removeHandler(handler)

        from core.logging_helper import setup_root_logger

        log_path = setup_root_logger()

        assert Path(log_path).exists()

    def test_setup_root_logger_configures_handlers(self, mock_config, tmp_path):
        """setup_root_logger configura handlers en root logger"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        root = logging.getLogger()
        for handler in root.handlers[:]:
            root.removeHandler(handler)

        from core.logging_helper import setup_root_logger

        setup_root_logger()

        root = logging.getLogger()
        assert len(root.handlers) >= 2  # File + Console

    def test_setup_root_logger_verbose_mode(self, mock_config, tmp_path):
        """setup_root_logger con verbose=True"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        root = logging.getLogger()
        for handler in root.handlers[:]:
            root.removeHandler(handler)

        from core.logging_helper import setup_root_logger

        setup_root_logger(verbose=True)

        root = logging.getLogger()
        stream_handlers = [h for h in root.handlers
                          if isinstance(h, logging.StreamHandler)
                          and not isinstance(h, logging.FileHandler)]

        for handler in stream_handlers:
            assert handler.level == logging.DEBUG


class TestLoggerOutput:
    """Tests para verificar output de logs"""

    def test_logger_writes_to_file(self, mock_config, tmp_path):
        """Logger escribe mensajes al archivo"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger = get_logger("test_output", log_file="test_output.log")
        logger.info("Test message for file")

        # Flush handlers
        for handler in logger.handlers:
            handler.flush()

        log_file = mock_config.logs_dir / "test_output.log"
        content = log_file.read_text()

        assert "Test message for file" in content

    def test_logger_includes_timestamp(self, mock_config, tmp_path):
        """Log incluye timestamp"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger = get_logger("test_timestamp", log_file="test_timestamp.log")
        logger.info("Timestamp test")

        for handler in logger.handlers:
            handler.flush()

        log_file = mock_config.logs_dir / "test_timestamp.log"
        content = log_file.read_text()

        # Debe tener formato de fecha
        assert "-" in content  # YYYY-MM-DD
        assert ":" in content  # HH:MM:SS

    def test_logger_includes_level(self, mock_config, tmp_path):
        """Log incluye nivel (INFO, DEBUG, etc)"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger = get_logger("test_level", log_file="test_level.log")
        logger.info("Info message")
        logger.warning("Warning message")

        for handler in logger.handlers:
            handler.flush()

        log_file = mock_config.logs_dir / "test_level.log"
        content = log_file.read_text()

        assert "INFO" in content
        assert "WARNING" in content

    def test_logger_debug_only_in_file_when_not_verbose(self, mock_config, tmp_path):
        """DEBUG solo va a archivo cuando verbose=False"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger = get_logger("test_debug_file", verbose=False, log_file="test_debug.log")
        logger.debug("Debug message")

        for handler in logger.handlers:
            handler.flush()

        log_file = mock_config.logs_dir / "test_debug.log"
        content = log_file.read_text()

        # DEBUG debe estar en archivo
        assert "DEBUG" in content
        assert "Debug message" in content


class TestLoggerEdgeCases:
    """Tests de casos borde"""

    def test_logger_creates_logs_dir_if_missing(self, mock_config, tmp_path):
        """get_logger crea directorio logs si no existe"""
        logs_dir = tmp_path / "nonexistent_logs"
        mock_config.logs_dir = logs_dir

        from core.logging_helper import get_logger

        logger = get_logger("test_creates_dir")

        assert logs_dir.exists()

    def test_logger_handles_special_chars_in_name(self, mock_config, tmp_path):
        """Logger maneja caracteres especiales en nombre"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        # Nombre con puntos (como __name__ de modulos)
        logger = get_logger("core.module.submodule")

        assert logger is not None

    def test_logger_unicode_messages(self, mock_config, tmp_path):
        """Logger maneja mensajes con unicode"""
        mock_config.logs_dir = tmp_path / "logs"
        mock_config.logs_dir.mkdir()

        from core.logging_helper import get_logger

        logger = get_logger("test_unicode", log_file="unicode.log")
        logger.info("Mensaje con acentos: diálisis, niño, año")

        for handler in logger.handlers:
            handler.flush()

        log_file = mock_config.logs_dir / "unicode.log"
        content = log_file.read_text(encoding='utf-8')

        assert "diálisis" in content
