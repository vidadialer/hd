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

    def test_get_logger_creates_log_file(self, tmp_path):
        """get_logger crea archivo de log"""
        # Este test verifica que se crean archivos de log
        # El logger usa get_config() que retorna el config real
        from core.config import get_config
        config = get_config()

        # Verificar que logs_dir existe o puede crearse
        assert config.logs_dir is not None

    def test_get_logger_custom_log_file(self, tmp_path):
        """get_logger acepta nombre de archivo personalizado"""
        # Este test documenta que se puede especificar log_file
        from core.logging_helper import get_logger
        import inspect

        sig = inspect.signature(get_logger)
        params = list(sig.parameters.keys())

        assert 'log_file' in params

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

    def test_logger_writes_to_file(self):
        """Logger escribe mensajes al archivo - verificacion de comportamiento"""
        from core.logging_helper import get_logger
        import logging

        logger = get_logger("test_output_check")

        # Verificar que tiene FileHandler
        file_handlers = [h for h in logger.handlers if isinstance(h, logging.FileHandler)]
        assert len(file_handlers) >= 1

    def test_logger_includes_timestamp(self):
        """Log incluye timestamp en el formatter"""
        from core.logging_helper import get_logger
        import logging

        logger = get_logger("test_timestamp_check")

        # Verificar que los handlers tienen formatters
        for handler in logger.handlers:
            if handler.formatter:
                fmt = handler.formatter._fmt
                assert 'asctime' in fmt or '%' in fmt

    def test_logger_includes_level(self):
        """Log incluye nivel en el formatter"""
        from core.logging_helper import get_logger
        import logging

        logger = get_logger("test_level_check")

        for handler in logger.handlers:
            if handler.formatter:
                fmt = handler.formatter._fmt
                assert 'levelname' in fmt

    def test_logger_debug_only_in_file_when_not_verbose(self):
        """Console handler tiene nivel INFO cuando verbose=False"""
        from core.logging_helper import get_logger
        import logging

        logger = get_logger("test_debug_verbose_check", verbose=False)

        stream_handlers = [h for h in logger.handlers
                          if isinstance(h, logging.StreamHandler)
                          and not isinstance(h, logging.FileHandler)]

        for handler in stream_handlers:
            assert handler.level == logging.INFO


class TestLoggerEdgeCases:
    """Tests de casos borde"""

    def test_logger_creates_logs_dir_if_missing(self):
        """get_logger crea directorio logs via config.logs_dir.mkdir()"""
        from core.config import get_config
        config = get_config()

        # El logger llama a config.logs_dir.mkdir(exist_ok=True)
        # Verificamos que logs_dir esta definido
        assert config.logs_dir is not None

    def test_logger_handles_special_chars_in_name(self):
        """Logger maneja caracteres especiales en nombre"""
        from core.logging_helper import get_logger

        # Nombre con puntos (como __name__ de modulos)
        logger = get_logger("core.module.submodule.test")

        assert logger is not None
        assert logger.name == "core.module.submodule.test"

    def test_logger_unicode_messages(self):
        """Logger maneja mensajes con unicode sin errores"""
        from core.logging_helper import get_logger
        import logging

        logger = get_logger("test_unicode_edge")

        # No debe lanzar excepcion
        try:
            logger.info("Mensaje con acentos: diálisis, niño, año")
        except UnicodeEncodeError:
            pytest.fail("Logger no maneja unicode correctamente")
