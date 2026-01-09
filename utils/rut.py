"""Utilidades para manejo de RUT chileno"""

import re
from typing import Optional


def clean_rut(rut: Optional[str]) -> str:
    """
    Elimina puntos y espacios del RUT

    Args:
        rut: RUT con formato "12.345.678-9" o similar

    Returns:
        RUT limpio "12345678-9" o "UNKNOWN" si es None/vacío

    Example:
        >>> clean_rut("12.345.678-9")
        "12345678-9"
        >>> clean_rut("  12 345 678-9  ")
        "12345678-9"
        >>> clean_rut(None)
        "UNKNOWN"
    """
    if not rut:
        return "UNKNOWN"

    # Eliminar puntos y espacios
    cleaned = re.sub(r'[.\s]', '', rut)

    return cleaned


def validate_rut(rut: str) -> bool:
    """
    Valida dígito verificador del RUT chileno usando algoritmo módulo 11

    Args:
        rut: RUT en formato "12345678-9" o "123456789"

    Returns:
        True si el RUT es válido, False si no

    Example:
        >>> validate_rut("12345678-9")
        True
        >>> validate_rut("12345678-0")
        False
    """
    # Limpiar y extraer número y dígito verificador
    cleaned = clean_rut(rut)

    # Separar número de dígito verificador
    match = re.match(r'^(\d{1,8})[-]?([0-9kK])$', cleaned)

    if not match:
        return False

    number_str, dv_str = match.groups()
    number = int(number_str)
    dv = dv_str.upper()

    # Calcular dígito verificador esperado
    suma = 0
    multiplicador = 2

    for digit in reversed(number_str):
        suma += int(digit) * multiplicador
        multiplicador += 1
        if multiplicador > 7:
            multiplicador = 2

    remainder = suma % 11
    expected_dv = 11 - remainder

    # Convertir a dígito verificador
    if expected_dv == 11:
        expected_dv_str = '0'
    elif expected_dv == 10:
        expected_dv_str = 'K'
    else:
        expected_dv_str = str(expected_dv)

    return dv == expected_dv_str


def format_rut(rut: str) -> str:
    """
    Formatea RUT al formato estándar "12.345.678-9"

    Args:
        rut: RUT sin formato "123456789" o "12345678-9"

    Returns:
        RUT formateado "12.345.678-9"

    Example:
        >>> format_rut("123456789")
        "12.345.678-9"
        >>> format_rut("12345678-9")
        "12.345.678-9"
    """
    cleaned = clean_rut(rut)

    if cleaned == "UNKNOWN":
        return cleaned

    # Extraer número y dígito verificador
    match = re.match(r'^(\d{1,8})[-]?([0-9kK])$', cleaned)

    if not match:
        return cleaned  # Retornar sin formato si no es válido

    number_str, dv = match.groups()

    # Agregar puntos cada 3 dígitos desde la derecha
    formatted_number = ""
    for i, digit in enumerate(reversed(number_str)):
        if i > 0 and i % 3 == 0:
            formatted_number = "." + formatted_number
        formatted_number = digit + formatted_number

    return f"{formatted_number}-{dv.upper()}"


def extract_rut_number(rut: str) -> Optional[int]:
    """
    Extrae solo el número del RUT (sin dígito verificador)

    Args:
        rut: RUT en cualquier formato

    Returns:
        Número como entero, o None si es inválido

    Example:
        >>> extract_rut_number("12.345.678-9")
        12345678
    """
    cleaned = clean_rut(rut)

    match = re.match(r'^(\d{1,8})[-]?[0-9kK]$', cleaned)

    if not match:
        return None

    return int(match.group(1))
