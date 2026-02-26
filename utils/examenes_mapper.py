"""
Mapper para transformar datos de laboratorios (CSV o Excel) al formato del formulario web.
"""

import pandas as pd
from pathlib import Path
from typing import Dict, Optional, List, Union
from .rut import clean_rut


class ExamenesMapper:
    """
    Mapea datos de laboratorios (CSV o Excel) al formato del formulario web de exámenes.

    Soporta archivos .csv y .xlsx con 32 columnas de datos médicos.
    El formulario web tiene 36 campos (input_1 a input_36).

    Ejemplos:
        >>> mapper = ExamenesMapper(Path("laboratorios.csv"))
        >>> mapper = ExamenesMapper(Path("laboratorios.xlsx"))
        >>> mapper = ExamenesMapper(Path("datos.xlsx"), sheet_name="Enero")
    """

    # Mapeo: columna CSV/Excel → input del formulario web
    # Nota: input_3 (QT) se formatea automáticamente de "hh:mm:ss" a "hh:mm"
    COLUMN_MAPPING = {
        'FILTRO': 'input_1',       # Tipo de filtro
        'PSE': 'input_2',          # Peso Seco Estimado
        'QT': 'input_3',           # Tiempo de diálisis (auto-formateado a hh:mm)
        'QB': 'input_4',           # Flujo de sangre
        'AV': 'input_5',           # Acceso Vascular
        'BUN_PRE': 'input_6',      # BUN Pre-diálisis
        'BUN_POST': 'input_7',     # BUN Post-diálisis
        'HB': 'input_8',           # Hemoglobina (Hto/Hb)
        'AST/GOT': 'input_10',     # AST/GOT
        'ALT/GPT': 'input_11',     # ALT/GPT
        'FA': 'input_12',          # Fosfatasa Alcalina
        'CREATININA': 'input_13',  # Creatinina
        'CALCIO': 'input_14',      # Calcio
        'FÓSFORO': 'input_15',     # Fósforo
        'CA x P': 'input_16',      # Calcio x Fósforo
        'BICARBONATO': 'input_17', # Bicarbonato
        'K': 'input_20',           # Potasio (K+)
        'ALBÚMINA': 'input_21',    # Albúmina
        'FERRITINA': 'input_22',   # Ferritina
        '%SAT': 'input_23',        # % Saturación
        'PTHI': 'input_24',        # PTH intacta
        'EQUI. KT/V': 'input_28',  # Equilibrado Kt/V
        'PRU': 'input_29',         # PRU
        'EPO': 'input_31',         # Eritropoyetina
        'VENOFER': 'input_32',     # Venofer
        'ROCALTROL': 'input_33',   # Rocaltrol
        'CINACALCET': 'input_34',  # Cinacalcet
        'PHOSLO': 'input_35',      # Phoslo
        'CALCIO1': 'input_36',     # Calcio suplementario
    }

    def __init__(self, file_path: Union[str, Path], sheet_name: Union[str, int] = 0):
        """
        Inicializa el mapper cargando archivo CSV o Excel.

        Args:
            file_path: Ruta al archivo de laboratorios (.csv o .xlsx)
            sheet_name: Nombre o índice de la hoja Excel (solo para .xlsx).
                       Por defecto usa la primera hoja (0).

        Raises:
            ValueError: Si el formato del archivo no es soportado
            FileNotFoundError: Si el archivo no existe
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"Archivo no encontrado: {file_path}")

        # Determinar tipo de archivo y cargar
        suffix = file_path.suffix.lower()

        if suffix == '.csv':
            # Cargar CSV probando múltiples encodings (todo como string)
            self.df = self._read_csv_with_fallback(file_path)
        elif suffix in ['.xlsx', '.xls']:
            # Cargar Excel (todo como string para evitar conversiones numéricas)
            self.df = pd.read_excel(file_path, sheet_name=sheet_name, engine='openpyxl', dtype=str)
        else:
            raise ValueError(f"Formato no soportado: {suffix}. Use .csv, .xlsx o .xls")

        # Limpiar nombres de columnas (quitar espacios al inicio/final)
        self.df.columns = self.df.columns.str.strip()

        # Crear índice por RUT limpio para búsqueda rápida
        self.df['RUT_LIMPIO'] = self.df['RUT'].apply(lambda x: clean_rut(str(x)))

    def _read_csv_with_fallback(self, file_path: Path) -> pd.DataFrame:
        """
        Lee CSV probando múltiples encodings hasta encontrar uno que funcione.

        Args:
            file_path: Ruta al archivo CSV

        Returns:
            DataFrame con los datos del CSV

        Raises:
            ValueError: Si ningún encoding funciona
        """
        # Lista de encodings a probar (en orden de preferencia)
        encodings = ['utf-8-sig', 'utf-8', 'latin-1', 'iso-8859-1', 'cp1252']

        last_error = None
        for encoding in encodings:
            try:
                # dtype=str para evitar conversiones numéricas (350 → 350.0)
                return pd.read_csv(file_path, encoding=encoding, dtype=str)
            except UnicodeDecodeError as e:
                last_error = e
                continue

        raise ValueError(f"No se pudo decodificar el archivo CSV. Último error: {last_error}")

    def get_patient_data(self, rut: str) -> Optional[Dict[str, str]]:
        """
        Obtiene datos de un paciente por RUT y los mapea al formato del formulario.

        Args:
            rut: RUT del paciente (en cualquier formato: "10.580.633-7" o "10580633-7")

        Returns:
            Diccionario con keys 'input_1' a 'input_36' (solo los que tienen datos),
            o None si el paciente no se encuentra en el CSV
        """
        # Limpiar RUT para matching
        clean_patient_rut = clean_rut(rut)

        # Buscar en el DataFrame
        matches = self.df[self.df['RUT_LIMPIO'] == clean_patient_rut]

        if matches.empty:
            return None

        # Tomar primera coincidencia (debería ser única)
        row = matches.iloc[0]

        # Mapear datos
        result = {}
        for csv_col, input_name in self.COLUMN_MAPPING.items():
            # Skip if column doesn't exist in DataFrame
            if csv_col not in self.df.columns:
                continue

            # Obtener valor de la columna
            value = row[csv_col]

            # Handle case where value might be a Series (shouldn't happen but defensive)
            if isinstance(value, pd.Series):
                if value.empty:
                    value = ""
                else:
                    value = value.iloc[0]

            # Convertir NaN a string vacío
            if pd.isna(value):
                value = ""
            else:
                value = str(value).strip()

                # Formato especial para input_3 (QT - Tiempo de diálisis)
                # Convertir de "hh:mm:ss" a "hh:mm" (sin segundos)
                if input_name == 'input_3' and ':' in value:
                    parts = value.split(':')
                    if len(parts) >= 2:
                        # Mantener solo horas y minutos
                        value = f"{parts[0]}:{parts[1]}"

            # Solo agregar si hay valor
            if value:
                result[input_name] = value

        return result

    def get_all_patients_ruts(self) -> List[str]:
        """
        Retorna lista de todos los RUTs en el archivo (limpios, sin puntos).

        Returns:
            Lista de RUTs en formato limpio (ej: "10580633-7")
        """
        return self.df['RUT_LIMPIO'].tolist()

    def get_patient_count(self) -> int:
        """Retorna el número total de pacientes en el archivo"""
        return len(self.df)
