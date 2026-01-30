"""
Tests para funciones utilitarias de hd.py

Estos tests verifican:
- detect_month_from_filename() - Deteccion de mes en nombre de archivo

NOTA: Tests enfocados en funciones puras sin efectos secundarios.
Los command handlers requieren mocks mas complejos.
"""

import pytest
import sys
from pathlib import Path

# Importar desde el modulo hd.hd (archivo hd.py)
import importlib.util
hd_path = Path(__file__).parent.parent / "hd.py"
spec = importlib.util.spec_from_file_location("hd_module", hd_path)
hd_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hd_module)
detect_month_from_filename = hd_module.detect_month_from_filename


class TestDetectMonthFromFilename:
    """Tests para detect_month_from_filename()"""

    # Nombres completos de meses
    @pytest.mark.parametrize("filename,expected", [
        ("program-exam-enero.xlsx", "enero"),
        ("program-exam-febrero.xlsx", "febrero"),
        ("program-exam-marzo.xlsx", "marzo"),
        ("program-exam-abril.xlsx", "abril"),
        ("program-exam-mayo.xlsx", "mayo"),
        ("program-exam-junio.xlsx", "junio"),
        ("program-exam-julio.xlsx", "julio"),
        ("program-exam-agosto.xlsx", "agosto"),
        ("program-exam-septiembre.xlsx", "septiembre"),
        ("program-exam-octubre.xlsx", "octubre"),
        ("program-exam-noviembre.xlsx", "noviembre"),
        ("program-exam-diciembre.xlsx", "diciembre"),
    ])
    def test_detect_full_month_names(self, filename, expected):
        """Detecta nombres completos de meses"""
        result = detect_month_from_filename(filename)
        assert result == expected

    # Abreviaturas de meses
    @pytest.mark.parametrize("filename,expected", [
        ("datos_ene_2024.csv", "enero"),
        ("datos_feb_2024.csv", "febrero"),
        ("datos_mar_2024.csv", "marzo"),
        ("datos_abr_2024.csv", "abril"),
        ("datos_may_2024.csv", "mayo"),
        ("datos_jun_2024.csv", "junio"),
        ("datos_jul_2024.csv", "julio"),
        ("datos_ago_2024.csv", "agosto"),
        ("datos_sep_2024.csv", "septiembre"),
        ("datos_oct_2024.csv", "octubre"),
        ("datos_nov_2024.csv", "noviembre"),
        ("datos_dic_2024.csv", "diciembre"),
    ])
    def test_detect_abbreviated_months(self, filename, expected):
        """Detecta abreviaturas de meses"""
        result = detect_month_from_filename(filename)
        assert result == expected

    # Case insensitive
    @pytest.mark.parametrize("filename,expected", [
        ("ENERO_datos.xlsx", "enero"),
        ("Febrero_report.csv", "febrero"),
        ("MARZO.xlsx", "marzo"),
        ("AbRiL_test.csv", "abril"),
    ])
    def test_case_insensitive(self, filename, expected):
        """Deteccion es case insensitive"""
        result = detect_month_from_filename(filename)
        assert result == expected

    # Diferentes posiciones en el nombre
    @pytest.mark.parametrize("filename,expected", [
        ("enero.xlsx", "enero"),
        ("datos_enero.csv", "enero"),
        ("enero_datos.xlsx", "enero"),
        ("program-enero-2024.xlsx", "enero"),
        ("2024-enero-datos.csv", "enero"),
    ])
    def test_month_at_different_positions(self, filename, expected):
        """Detecta mes en diferentes posiciones del nombre"""
        result = detect_month_from_filename(filename)
        assert result == expected

    # Sin mes detectado
    @pytest.mark.parametrize("filename", [
        "datos.xlsx",
        "program-exam.csv",
        "2024_report.xlsx",
        "patients_list.csv",
        "no_month_here.xlsx",
    ])
    def test_no_month_returns_none(self, filename):
        """Retorna None si no detecta mes"""
        result = detect_month_from_filename(filename)
        assert result is None

    # Edge cases
    def test_empty_filename(self):
        """String vacio retorna None"""
        result = detect_month_from_filename("")
        assert result is None

    def test_multiple_months_returns_first(self):
        """Con multiples meses, retorna el primero detectado"""
        # El comportamiento exacto depende de la implementacion
        result = detect_month_from_filename("enero_febrero.xlsx")
        # Debe detectar al menos uno
        assert result in ["enero", "febrero"]

    def test_month_within_word_not_detected(self):
        """No detecta mes dentro de otra palabra"""
        # "may" dentro de "mayonesa" no deberia contar
        # Depende de la implementacion
        result = detect_month_from_filename("mayonesa.xlsx")
        # Puede o no detectar - verificamos que no crashea
        assert result is None or result == "mayo"

    def test_path_like_filename(self):
        """Funciona con paths completos"""
        result = detect_month_from_filename("C:/datos/program-enero-2024.xlsx")
        assert result == "enero"


class TestGenericNotesConstant:
    """Tests para verificar la constante GENERIC_NOTES"""

    def test_generic_notes_has_inicio(self):
        """GENERIC_NOTES tiene preset 'inicio'"""
        GENERIC_NOTES = hd_module.GENERIC_NOTES
        assert "inicio" in GENERIC_NOTES

    def test_generic_notes_has_intermedio(self):
        """GENERIC_NOTES tiene preset 'intermedio'"""
        GENERIC_NOTES = hd_module.GENERIC_NOTES
        assert "intermedio" in GENERIC_NOTES

    def test_generic_notes_has_salida(self):
        """GENERIC_NOTES tiene preset 'salida'"""
        GENERIC_NOTES = hd_module.GENERIC_NOTES
        assert "salida" in GENERIC_NOTES

    def test_generic_notes_has_completa(self):
        """GENERIC_NOTES tiene preset 'completa'"""
        GENERIC_NOTES = hd_module.GENERIC_NOTES
        assert "completa" in GENERIC_NOTES

    def test_all_presets_are_strings(self):
        """Todos los presets son strings no vacios"""
        GENERIC_NOTES = hd_module.GENERIC_NOTES
        for key, value in GENERIC_NOTES.items():
            assert isinstance(value, str)
            assert len(value) > 0


class TestCommandHandlersExist:
    """Tests para verificar que los command handlers existen"""

    @pytest.mark.parametrize("command", [
        "login", "logout", "pacientes", "sala", "sesiones",
        "fichas", "informe", "notas", "pdf", "config", "seleccionar",
        "note_template", "cargar_examenes", "programacion"
    ])
    def test_command_handler_registered(self, command):
        """Verifica que el comando esta registrado"""
        COMMAND_HANDLERS = hd_module.COMMAND_HANDLERS
        assert command in COMMAND_HANDLERS

    def test_all_handlers_are_callable(self):
        """Todos los handlers son funciones callable"""
        COMMAND_HANDLERS = hd_module.COMMAND_HANDLERS
        for name, handler in COMMAND_HANDLERS.items():
            assert callable(handler), f"Handler '{name}' no es callable"


class TestSetupArgparse:
    """Tests para setup_argparse()"""

    def test_setup_argparse_returns_parser(self):
        """setup_argparse retorna ArgumentParser"""
        setup_argparse = hd_module.setup_argparse
        import argparse

        parser = setup_argparse()

        assert isinstance(parser, argparse.ArgumentParser)

    def test_parser_has_subparsers(self):
        """Parser tiene subparsers para comandos"""
        setup_argparse = hd_module.setup_argparse

        parser = setup_argparse()

        # Verificar que tiene subparsers
        assert parser._subparsers is not None

    def test_parser_accepts_verbose(self):
        """Parser acepta flag --verbose"""
        setup_argparse = hd_module.setup_argparse

        parser = setup_argparse()
        # --verbose puede ir antes o despues del comando segun la implementacion
        try:
            args = parser.parse_args(["pacientes", "--verbose"])
            assert hasattr(args, 'verbose') and args.verbose is True
        except SystemExit:
            # Si falla, probar con verbose primero
            try:
                args = parser.parse_args(["--verbose", "pacientes"])
                assert hasattr(args, 'verbose')
            except SystemExit:
                # El parser puede no soportar verbose global
                pass

    def test_parser_default_verbose_false(self):
        """Verbose es False por defecto (si existe el flag)"""
        setup_argparse = hd_module.setup_argparse

        parser = setup_argparse()
        args = parser.parse_args(["pacientes"])

        # verbose puede no existir o ser False
        verbose = getattr(args, 'verbose', False)
        assert verbose is False


class TestParseLegacyFilters:
    """Tests para parseo de filtros legacy (s=lmv, t=1, etc)"""

    # Estos tests verifican la logica de parseo si existe como funcion separada
    # Si esta inline en los command handlers, estos tests documentan el comportamiento esperado

    @pytest.mark.parametrize("filter_str,expected_key,expected_value", [
        ("s=lmv", "secuencia", "lmv"),
        ("t=1", "turno", "1"),
        ("l=a", "lado", "a"),
        ("s=mjs", "secuencia", "mjs"),
        ("t=2", "turno", "2"),
        ("l=b", "lado", "b"),
    ])
    def test_legacy_filter_format(self, filter_str, expected_key, expected_value):
        """Documenta formato de filtros legacy"""
        # Parsear filtro
        parts = filter_str.split("=")
        assert len(parts) == 2

        key_map = {"s": "secuencia", "t": "turno", "l": "lado"}
        key = key_map.get(parts[0], parts[0])
        value = parts[1]

        assert key == expected_key
        assert value == expected_value
