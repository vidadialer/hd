"""
Tests para utils/patients.py - Filtrado y seleccion de pacientes

Estos tests verifican:
- Determinacion de lado por monitor
- Normalizacion de valores de filtro
- Filtrado por secuencia, turno, lado, estado
- Filtrado por RUTs y tags
- Ordenamiento de pacientes
- Seleccion y toggle de pacientes
"""

import pytest
from utils.patients import PatientFilter, PatientSelector


class TestPatientFilterGetLado:
    """Tests para PatientFilter.get_lado()"""

    @pytest.mark.parametrize("monitor,expected", [
        (1, "A"), (2, "A"), (3, "A"), (4, "A"), (5, "A"), (6, "A"),
        (7, "B"), (8, "B"), (9, "B"), (10, "B"), (11, "B"), (12, "B"),
        (13, "C"), (14, "C"), (15, "C"), (16, "C"), (17, "C"), (18, "C"),
        (19, "R"), (20, "R"), (21, "R"),
    ])
    def test_get_lado_valid_monitors(self, monitor, expected):
        """Monitores 1-21 se mapean correctamente a lados"""
        assert PatientFilter.get_lado(monitor) == expected

    def test_get_lado_zero(self):
        """Monitor 0 retorna Otros"""
        assert PatientFilter.get_lado(0) == "Otros"

    def test_get_lado_negative(self):
        """Monitor negativo retorna Otros"""
        assert PatientFilter.get_lado(-1) == "Otros"

    def test_get_lado_above_21(self):
        """Monitor mayor a 21 retorna Otros"""
        assert PatientFilter.get_lado(22) == "Otros"
        assert PatientFilter.get_lado(100) == "Otros"

    def test_get_lado_string_number(self):
        """String numerico se convierte"""
        assert PatientFilter.get_lado("5") == "A"
        assert PatientFilter.get_lado("10") == "B"

    def test_get_lado_invalid_string(self):
        """String no numerico retorna Otros"""
        assert PatientFilter.get_lado("abc") == "Otros"
        assert PatientFilter.get_lado("") == "Otros"

    def test_get_lado_none(self):
        """None retorna Otros"""
        assert PatientFilter.get_lado(None) == "Otros"


class TestPatientFilterNormalize:
    """Tests para PatientFilter.normalize_filter_value()"""

    # Secuencia
    @pytest.mark.parametrize("value,expected", [
        ("lmv", "LMV"),
        ("LMV", "LMV"),
        ("l", "LMV"),
        ("mjs", "MJS"),
        ("MJS", "MJS"),
        ("m", "MJS"),
        ("", "Todos"),
        ("todos", "Todos"),
        (None, "Todos"),
    ])
    def test_normalize_secuencia(self, value, expected):
        """Normaliza valores de secuencia"""
        result = PatientFilter.normalize_filter_value("secuencia", value)
        assert result == expected

    # Turno
    @pytest.mark.parametrize("value,expected", [
        ("1", "Mañana"),
        ("m", "Mañana"),
        ("mañana", "Mañana"),
        ("manana", "Mañana"),
        ("2", "Medio día"),
        ("md", "Medio día"),
        ("medio", "Medio día"),
        ("medio día", "Medio día"),
        ("medio dia", "Medio día"),
        ("3", "Tarde"),
        ("t", "Tarde"),
        ("tarde", "Tarde"),
    ])
    def test_normalize_turno(self, value, expected):
        """Normaliza valores de turno"""
        result = PatientFilter.normalize_filter_value("turno", value)
        assert result == expected

    # Lado
    @pytest.mark.parametrize("value,expected", [
        ("a", "A"),
        ("A", "A"),
        ("lado a", "A"),
        ("b", "B"),
        ("c", "C"),
        ("r", "R"),
        ("o", "Otros"),
        ("otros", "Otros"),
    ])
    def test_normalize_lado(self, value, expected):
        """Normaliza valores de lado"""
        result = PatientFilter.normalize_filter_value("lado", value)
        assert result == expected


class TestPatientFilterPatients:
    """Tests para PatientFilter.filter_patients()"""

    def test_filter_by_secuencia_lmv(self, sample_patients):
        """Filtra por secuencia LMV"""
        result = PatientFilter.filter_patients(sample_patients, secuencia="lmv")
        assert len(result) == 3  # Juan, Pedro, Carlos
        for p in result:
            assert p["secuencia"] == "LMV"

    def test_filter_by_secuencia_mjs(self, sample_patients):
        """Filtra por secuencia MJS"""
        result = PatientFilter.filter_patients(sample_patients, secuencia="mjs")
        assert len(result) == 2  # Maria, Ana
        for p in result:
            assert p["secuencia"] == "MJS"

    def test_filter_by_turno_manana(self, sample_patients):
        """Filtra por turno Mañana"""
        result = PatientFilter.filter_patients(sample_patients, turno="1")
        assert len(result) == 3  # Juan, Ana, Carlos
        for p in result:
            assert p["turno"] == "Mañana"

    def test_filter_by_turno_medio_dia(self, sample_patients):
        """Filtra por turno Medio dia"""
        result = PatientFilter.filter_patients(sample_patients, turno="2")
        assert len(result) == 1  # Maria
        assert result[0]["nombres"] == "Maria Isabel"

    def test_filter_by_turno_tarde(self, sample_patients):
        """Filtra por turno Tarde"""
        result = PatientFilter.filter_patients(sample_patients, turno="3")
        assert len(result) == 1  # Pedro
        assert result[0]["nombres"] == "Pedro Antonio"

    def test_filter_by_lado_a(self, sample_patients):
        """Filtra por lado A (monitores 1-6)"""
        result = PatientFilter.filter_patients(sample_patients, lado="a")
        assert len(result) == 2  # Juan (3), Carlos (1)
        for p in result:
            assert 1 <= p["monitor"] <= 6

    def test_filter_by_lado_b(self, sample_patients):
        """Filtra por lado B (monitores 7-12)"""
        result = PatientFilter.filter_patients(sample_patients, lado="b")
        assert len(result) == 1  # Maria (8)
        assert result[0]["monitor"] == 8

    def test_filter_by_lado_c(self, sample_patients):
        """Filtra por lado C (monitores 13-18)"""
        result = PatientFilter.filter_patients(sample_patients, lado="c")
        assert len(result) == 1  # Pedro (15)
        assert result[0]["monitor"] == 15

    def test_filter_by_lado_r(self, sample_patients):
        """Filtra por lado R (monitores 19-21)"""
        result = PatientFilter.filter_patients(sample_patients, lado="r")
        assert len(result) == 1  # Ana (20)
        assert result[0]["monitor"] == 20

    def test_filter_by_estado_activo(self, sample_patients):
        """Filtra por estado ACTIVO"""
        result = PatientFilter.filter_patients(sample_patients, estado="ACTIVO")
        assert len(result) == 4
        for p in result:
            assert p["estado"] == "ACTIVO"

    def test_filter_by_estado_inactivo(self, sample_patients):
        """Filtra por estado INACTIVO"""
        result = PatientFilter.filter_patients(sample_patients, estado="INACTIVO")
        assert len(result) == 1
        assert result[0]["nombres"] == "Ana Rosa"

    def test_filter_combined(self, sample_patients):
        """Filtra con multiples criterios"""
        result = PatientFilter.filter_patients(
            sample_patients,
            secuencia="lmv",
            turno="1",
            lado="a"
        )
        # LMV + Mañana + Lado A = Juan (3) y Carlos (1)
        assert len(result) == 2

    def test_filter_no_match(self, sample_patients):
        """Filtro sin coincidencias retorna lista vacia"""
        result = PatientFilter.filter_patients(
            sample_patients,
            secuencia="mjs",
            turno="3"  # No hay MJS + Tarde
        )
        assert len(result) == 0

    def test_filter_none_returns_all(self, sample_patients):
        """Sin filtros retorna todos"""
        result = PatientFilter.filter_patients(sample_patients)
        assert len(result) == len(sample_patients)


class TestPatientFilterByRuts:
    """Tests para PatientFilter.filter_by_ruts()"""

    def test_filter_by_single_rut(self, sample_patients):
        """Filtra por un solo RUT"""
        result = PatientFilter.filter_by_ruts(sample_patients, {"12345678-9"})
        assert len(result) == 1
        assert result[0]["nombres"] == "Juan Carlos"

    def test_filter_by_multiple_ruts(self, sample_patients):
        """Filtra por multiples RUTs"""
        ruts = {"12345678-9", "98765432-1"}
        result = PatientFilter.filter_by_ruts(sample_patients, ruts)
        assert len(result) == 2

    def test_filter_by_nonexistent_rut(self, sample_patients):
        """RUT inexistente retorna vacio"""
        result = PatientFilter.filter_by_ruts(sample_patients, {"00000000-0"})
        assert len(result) == 0

    def test_filter_by_empty_set(self, sample_patients):
        """Set vacio retorna vacio"""
        result = PatientFilter.filter_by_ruts(sample_patients, set())
        assert len(result) == 0


class TestPatientFilterByTags:
    """Tests para PatientFilter.filter_by_tags()"""

    def test_filter_by_exact_tag(self, sample_patients):
        """Filtra por tag exacto (usando campo tag)"""
        result = PatientFilter.filter_by_tags(sample_patients, ["#juancarlos"])
        assert len(result) == 1
        assert result[0]["nombres"] == "Juan Carlos"

    def test_filter_by_partial_name(self, sample_patients):
        """Filtra por nombre parcial"""
        result = PatientFilter.filter_by_tags(sample_patients, ["#maria"])
        assert len(result) == 1
        assert result[0]["nombres"] == "Maria Isabel"

    def test_filter_by_multiple_tags(self, sample_patients):
        """Filtra por multiples tags"""
        result = PatientFilter.filter_by_tags(sample_patients, ["#juan", "#maria"])
        assert len(result) == 2

    def test_filter_tag_case_insensitive(self, sample_patients):
        """Busqueda de tags es case insensitive"""
        result = PatientFilter.filter_by_tags(sample_patients, ["#JUANCARLOS"])
        assert len(result) == 1

    def test_filter_tag_without_hash(self, sample_patients):
        """Funciona sin # al inicio"""
        result = PatientFilter.filter_by_tags(sample_patients, ["juancarlos"])
        assert len(result) == 1

    def test_filter_tag_no_match(self, sample_patients):
        """Tag sin coincidencia retorna vacio"""
        result = PatientFilter.filter_by_tags(sample_patients, ["#noexiste"])
        assert len(result) == 0

    def test_filter_tag_no_duplicates(self, sample_patients):
        """No retorna duplicados aunque haya multiples matches"""
        # Ambos tags coinciden con Juan
        result = PatientFilter.filter_by_tags(sample_patients, ["#juan", "#juancarlos"])
        # Deberia haber solo 1 Juan, no 2
        juan_count = sum(1 for p in result if "Juan" in p["nombres"])
        assert juan_count == 1


class TestPatientFilterSortPatients:
    """Tests para PatientFilter.sort_patients()"""

    def test_sort_by_secuencia_turno_monitor(self, sample_patients):
        """Ordena por secuencia, turno y monitor"""
        result = PatientFilter.sort_patients(sample_patients)

        # Verificar que esta ordenado
        for i in range(len(result) - 1):
            current = result[i]
            next_p = result[i + 1]

            # Comparar tupla de ordenamiento
            current_key = (current["secuencia"], current["turno"], current["monitor"])
            next_key = (next_p["secuencia"], next_p["turno"], next_p["monitor"])
            assert current_key <= next_key

    def test_sort_preserves_all_patients(self, sample_patients):
        """Sort no pierde pacientes"""
        result = PatientFilter.sort_patients(sample_patients)
        assert len(result) == len(sample_patients)

    def test_sort_empty_list(self):
        """Sort de lista vacia retorna vacia"""
        result = PatientFilter.sort_patients([])
        assert result == []


class TestPatientSelector:
    """Tests para PatientSelector"""

    def test_toggle_selection_select(self, sample_patients):
        """Toggle selecciona paciente no seleccionado"""
        selector = PatientSelector(sample_patients)
        result = selector.toggle_selection("12345678-9")
        assert result is True
        assert "12345678-9" in selector.selected_ruts

    def test_toggle_selection_deselect(self, sample_patients):
        """Toggle deselecciona paciente seleccionado"""
        selector = PatientSelector(sample_patients)
        selector.toggle_selection("12345678-9")  # Seleccionar
        result = selector.toggle_selection("12345678-9")  # Deseleccionar
        assert result is False
        assert "12345678-9" not in selector.selected_ruts

    def test_select_all(self, sample_patients):
        """Selecciona todos los pacientes"""
        selector = PatientSelector(sample_patients)
        count = selector.select_all()
        assert count == len(sample_patients)
        assert len(selector.selected_ruts) == len(sample_patients)

    def test_select_all_filtered(self, sample_patients):
        """Selecciona solo pacientes filtrados"""
        selector = PatientSelector(sample_patients)
        filtered = PatientFilter.filter_patients(sample_patients, secuencia="lmv")
        count = selector.select_all(filtered)
        assert count == 3  # Solo LMV

    def test_deselect_all(self, sample_patients):
        """Deselecciona todos"""
        selector = PatientSelector(sample_patients)
        selector.select_all()
        remaining = selector.deselect_all()
        assert remaining == 0
        assert len(selector.selected_ruts) == 0

    def test_deselect_all_filtered(self, sample_patients):
        """Deselecciona solo pacientes filtrados"""
        selector = PatientSelector(sample_patients)
        selector.select_all()  # Seleccionar todos (5)

        # Deseleccionar solo MJS (2)
        filtered = PatientFilter.filter_patients(sample_patients, secuencia="mjs")
        remaining = selector.deselect_all(filtered)

        assert remaining == 3  # Quedan 3 LMV

    def test_get_selected_patients(self, sample_patients):
        """Retorna pacientes seleccionados como dicts"""
        selector = PatientSelector(sample_patients)
        selector.toggle_selection("12345678-9")
        selector.toggle_selection("98765432-1")

        selected = selector.get_selected_patients()
        assert len(selected) == 2
        ruts = {p["run"] for p in selected}
        assert ruts == {"12345678-9", "98765432-1"}

    def test_select_by_tags(self, sample_patients):
        """Selecciona pacientes por tags"""
        selector = PatientSelector(sample_patients)
        count = selector.select_by_tags(["#juan", "#maria"])
        assert count == 2
        assert "12345678-9" in selector.selected_ruts
        assert "98765432-1" in selector.selected_ruts


class TestPatientFilterConstants:
    """Tests para constantes de PatientFilter"""

    def test_secuencia_values(self):
        """Valores de secuencia definidos"""
        assert "LMV" in PatientFilter.SECUENCIA_VALUES
        assert "MJS" in PatientFilter.SECUENCIA_VALUES

    def test_turno_values(self):
        """Valores de turno definidos"""
        assert "Mañana" in PatientFilter.TURNO_VALUES
        assert "Medio día" in PatientFilter.TURNO_VALUES
        assert "Tarde" in PatientFilter.TURNO_VALUES

    def test_lado_values(self):
        """Valores de lado definidos"""
        expected = ["A", "B", "C", "R", "Otros"]
        assert PatientFilter.LADO_VALUES == expected
