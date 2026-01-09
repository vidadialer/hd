"""Filtrado, sorting y selección de pacientes"""

from typing import List, Dict, Optional, Set
import logging


class PatientFilter:
    """Filtra y ordena listas de pacientes por diferentes criterios"""

    SECUENCIA_VALUES = ["LMV", "MJS"]
    TURNO_VALUES = ["Mañana", "Medio día", "Tarde"]
    LADO_VALUES = ["A", "B", "C", "R", "Otros"]

    @staticmethod
    def get_lado(monitor) -> str:
        """
        Determina el lado de la sala basado en el número de monitor

        Args:
            monitor: Número de monitor (1-21), puede ser int o str

        Returns:
            Lado: "A", "B", "C", "R", o "Otros"
        """
        # Intentar convertir a int si es string
        if isinstance(monitor, str):
            try:
                monitor = int(monitor)
            except (ValueError, TypeError):
                return "Otros"

        if not isinstance(monitor, int):
            return "Otros"

        if 1 <= monitor <= 6:
            return "A"
        elif 7 <= monitor <= 12:
            return "B"
        elif 13 <= monitor <= 18:
            return "C"
        elif 19 <= monitor <= 21:
            return "R"
        else:
            return "Otros"

    @staticmethod
    def normalize_filter_value(key: str, value: str) -> str:
        """
        Normaliza valores abreviados de filtros a valores completos

        Args:
            key: Tipo de filtro ("secuencia", "turno", "lado")
            value: Valor a normalizar

        Returns:
            Valor normalizado

        Example:
            >>> normalize_filter_value('turno', '1')
            'Mañana'
            >>> normalize_filter_value('secuencia', 'lmv')
            'LMV'
        """
        if not value or value.lower() == 'todos':
            return 'Todos'

        val_lower = value.lower()

        if key == 'secuencia':
            if val_lower in ['lmv', 'l']:
                return 'LMV'
            if val_lower in ['mjs', 'm']:
                return 'MJS'
            return value

        elif key == 'turno':
            if val_lower in ['1', 'm', 'mañana', 'manana']:
                return 'Mañana'
            if val_lower in ['2', 'md', 'medio', 'medio día', 'medio dia']:
                return 'Medio día'
            if val_lower in ['3', 't', 'tarde']:
                return 'Tarde'
            return value

        elif key == 'lado':
            if val_lower in ['a', 'lado a']:
                return 'A'
            if val_lower in ['b', 'lado b']:
                return 'B'
            if val_lower in ['c', 'lado c']:
                return 'C'
            if val_lower in ['r', 'lado r']:
                return 'R'
            if val_lower in ['o', 'otros']:
                return 'Otros'
            return value.upper()

        return value

    @classmethod
    def filter_patients(
        cls,
        patients: List[Dict],
        secuencia: Optional[str] = None,
        turno: Optional[str] = None,
        lado: Optional[str] = None,
        estado: Optional[str] = None
    ) -> List[Dict]:
        """
        Filtra lista de pacientes por criterios

        Args:
            patients: Lista de pacientes
            secuencia: Filtro por secuencia ("LMV", "MJS", o None para todos)
            turno: Filtro por turno ("Mañana", "Medio día", "Tarde", o None)
            lado: Filtro por lado ("A", "B", "C", "R", "Otros", o None)
            estado: Filtro por estado (ej: "ACTIVO", o None)

        Returns:
            Lista filtrada de pacientes
        """
        filtered = []

        # Normalizar filtros
        secuencia_norm = cls.normalize_filter_value('secuencia', secuencia) if secuencia else 'Todos'
        turno_norm = cls.normalize_filter_value('turno', turno) if turno else 'Todos'
        lado_norm = cls.normalize_filter_value('lado', lado) if lado else 'Todos'

        for p in patients:
            # Filtro secuencia
            if secuencia_norm != "Todos" and str(p.get('secuencia', '')) != secuencia_norm:
                continue

            # Filtro turno (comparación flexible: acepta número o texto)
            if turno_norm != "Todos":
                patient_turno = str(p.get('turno', ''))
                # Normalizar turno del paciente si es número
                if patient_turno in ['1', '2', '3']:
                    turno_map = {'1': 'Mañana', '2': 'Medio día', '3': 'Tarde'}
                    patient_turno = turno_map.get(patient_turno, patient_turno)

                if patient_turno != turno_norm:
                    continue

            # Filtro lado
            if lado_norm != "Todos":
                patient_lado = cls.get_lado(p.get('monitor'))
                if patient_lado != lado_norm:
                    continue

            # Filtro estado
            if estado and str(p.get('estado', '')).upper() != estado.upper():
                continue

            filtered.append(p)

        return filtered

    @staticmethod
    def filter_by_ruts(patients: List[Dict], ruts: Set[str]) -> List[Dict]:
        """
        Filtra pacientes por conjunto de RUTs

        Args:
            patients: Lista de pacientes
            ruts: Set de RUTs a incluir

        Returns:
            Lista filtrada
        """
        return [p for p in patients if p.get('run') in ruts]

    @staticmethod
    def filter_by_tags(patients: List[Dict], tags: List[str]) -> List[Dict]:
        """
        Filtra pacientes por tags (#nombre_apellido)

        Args:
            patients: Lista de pacientes
            tags: Lista de tags (ej: ["#juan", "#maria"])

        Returns:
            Lista filtrada de pacientes que coinciden con algún tag
        """
        matched = []

        for tag in tags:
            # Limpiar tag (quitar # y espacios)
            clean_tag = tag.replace('#', '').lower().replace(" ", "")

            for p in patients:
                # Prioridad 1: Usar campo 'tag' si existe (más preciso)
                patient_tag = p.get('tag', '').lower().replace('#', '').replace(" ", "")

                if patient_tag:
                    # Extraer la parte antes del _ (antes del RUT)
                    tag_name_part = patient_tag.split('_')[0] if '_' in patient_tag else patient_tag

                    # Buscar coincidencia en la parte del nombre (antes del RUT)
                    if clean_tag in tag_name_part:
                        if p not in matched:
                            matched.append(p)
                        continue

                # Fallback: Construir nombre completo sin espacios
                full_name = (
                    p.get('nombres', '') + p.get('apellidos', '')
                ).lower().replace(" ", "")

                if clean_tag in full_name and p not in matched:
                    matched.append(p)

        return matched

    @staticmethod
    def sort_patients(patients: List[Dict]) -> List[Dict]:
        """
        Ordena pacientes por secuencia, turno y monitor

        Args:
            patients: Lista de pacientes

        Returns:
            Lista ordenada
        """
        def sort_key(p):
            monitor = p.get('monitor', 999)
            # Asegurar que monitor sea int
            monitor_val = monitor if isinstance(monitor, int) else 999

            return (
                str(p.get('secuencia', '')),
                str(p.get('turno', '')),
                monitor_val
            )

        return sorted(patients, key=sort_key)


class PatientSelector:
    """Gestiona selección de pacientes y guarda selected_patients.json"""

    def __init__(self, patients: List[Dict]):
        self.patients = patients
        self.selected_ruts: Set[str] = set()
        self.logger = logging.getLogger(__name__)

    def toggle_selection(self, rut: str) -> bool:
        """
        Alterna selección de un paciente

        Returns:
            True si ahora está seleccionado, False si fue deseleccionado
        """
        if rut in self.selected_ruts:
            self.selected_ruts.remove(rut)
            return False
        else:
            self.selected_ruts.add(rut)
            return True

    def select_all(self, filtered: Optional[List[Dict]] = None) -> int:
        """
        Selecciona todos los pacientes (o solo los filtrados)

        Returns:
            Número de pacientes seleccionados
        """
        patients_to_select = filtered if filtered is not None else self.patients

        for p in patients_to_select:
            rut = p.get('run')
            if rut:
                self.selected_ruts.add(rut)

        return len(self.selected_ruts)

    def deselect_all(self, filtered: Optional[List[Dict]] = None) -> int:
        """
        Deselecciona todos los pacientes (o solo los filtrados)

        Returns:
            Número de pacientes que quedaron seleccionados
        """
        patients_to_deselect = filtered if filtered is not None else self.patients

        for p in patients_to_deselect:
            rut = p.get('run')
            if rut and rut in self.selected_ruts:
                self.selected_ruts.remove(rut)

        return len(self.selected_ruts)

    def get_selected_patients(self) -> List[Dict]:
        """Retorna lista de diccionarios de pacientes seleccionados"""
        return [p for p in self.patients if p.get('run') in self.selected_ruts]

    def select_by_tags(self, tags: List[str]) -> int:
        """
        Selecciona pacientes por tags

        Args:
            tags: Lista de tags (ej: ["#juan", "#maria"])

        Returns:
            Número de pacientes seleccionados
        """
        matched = PatientFilter.filter_by_tags(self.patients, tags)

        for p in matched:
            rut = p.get('run')
            if rut:
                self.selected_ruts.add(rut)

        return len(matched)
