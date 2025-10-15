"""
Utilidades para el manejo de tiempo en el optimizador de rutas.
Proporciona funciones para convertir, formatear y manipular representaciones de tiempo.
"""
import re
from datetime import datetime, timedelta
from typing import Optional


def is_valid_time_format(time_str: str) -> bool:
    """
    Valida que un string esté en formato "HH:MM" y que las horas y minutos estén en rangos válidos.

    Args:
        time_str: String en formato "HH:MM"

    Returns:
        bool: True si el formato es válido, False en caso contrario

    Ejemplos:
        >>> is_valid_time_format("09:30")
        True
        >>> is_valid_time_format("24:00")
        False
    """
    if not isinstance(time_str, str):
        return False

    pattern = r'^([01]\d|2[0-3]):([0-5]\d)$'
    return bool(re.match(pattern, time_str))


def parse_time_to_minutes(time_str: str) -> int:
    """
    Convierte un string en formato "HH:MM" a minutos desde la medianoche.

    Args:
        time_str: String en formato "HH:MM"

    Returns:
        int: Minutos desde la medianoche

    Raises:
        ValueError: Si el formato de tiempo es inválido

    Ejemplos:
        >>> parse_time_to_minutes("09:30")
        570
        >>> parse_time_to_minutes("14:15")
        855
    """
    if not is_valid_time_format(time_str):
        raise ValueError(f"Formato de tiempo inválido: {time_str}. Use el formato 'HH:MM'")

    hours, minutes = map(int, time_str.split(':'))
    return hours * 60 + minutes


def format_minutes_to_time(minutes: int) -> str:
    """
    Convierte minutos desde la medianoche a un string en formato "HH:MM".

    Args:
        minutes: Minutos desde la medianoche

    Returns:
        str: Tiempo en formato "HH:MM"

    Ejemplos:
        >>> format_minutes_to_time(570)
        '09:30'
        >>> format_minutes_to_time(1450)  # > 24 horas
        '00:10'
    """
    if not isinstance(minutes, (int, float)):
        raise ValueError(f"Los minutos deben ser un número, recibido: {type(minutes)}")

    # Normalizar minutos para que esté dentro de un día (0-1439)
    minutes = int(minutes) % 1440

    hours, mins = divmod(minutes, 60)
    return f"{hours:02d}:{mins:02d}"


def calculate_minutes_difference(start: str, end: str) -> int:
    """
    Calcula la diferencia en minutos entre dos tiempos en formato "HH:MM".

    Args:
        start: Tiempo inicial en formato "HH:MM"
        end: Tiempo final en formato "HH:MM"

    Returns:
        int: Diferencia en minutos

    Raises:
        ValueError: Si alguno de los formatos de tiempo es inválido

    Ejemplos:
        >>> calculate_minutes_difference("09:00", "18:00")
        540
        >>> calculate_minutes_difference("23:00", "01:00")  # Cruce de medianoche
        120
    """
    start_minutes = parse_time_to_minutes(start)
    end_minutes = parse_time_to_minutes(end)

    # Manejar caso de cruce de medianoche
    if end_minutes < start_minutes:
        end_minutes += 1440  # Agregar 24 horas

    return end_minutes - start_minutes


def add_minutes_to_time(base_time: str, minutes: int) -> str:
    """
    Añade minutos a un tiempo base en formato "HH:MM".

    Args:
        base_time: Tiempo base en formato "HH:MM"
        minutes: Minutos a agregar (puede ser negativo)

    Returns:
        str: Nuevo tiempo en formato "HH:MM"

    Raises:
        ValueError: Si el formato de tiempo es inválido

    Ejemplos:
        >>> add_minutes_to_time("09:00", 90)
        '10:30'
        >>> add_minutes_to_time("23:45", 30)
        '00:15'
    """
    base_minutes = parse_time_to_minutes(base_time)
    new_minutes = base_minutes + minutes
    return format_minutes_to_time(new_minutes)


def time_to_datetime(time_str: str, date_str: str) -> datetime:
    """
    Combina una fecha "YYYY-MM-DD" y una hora "HH:MM" en un objeto datetime.

    Args:
        time_str: Hora en formato "HH:MM"
        date_str: Fecha en formato "YYYY-MM-DD"

    Returns:
        datetime: Objeto datetime combinado

    Raises:
        ValueError: Si alguno de los formatos es inválido

    Ejemplos:
        >>> time_to_datetime("09:30", "2025-10-15")
        datetime.datetime(2025, 10, 15, 9, 30)
    """
    if not is_valid_time_format(time_str):
        raise ValueError(f"Formato de tiempo inválido: {time_str}")

    try:
        # Validar formato de fecha
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"Formato de fecha inválido: {date_str}. Use el formato 'YYYY-MM-DD'")

    hours, minutes = map(int, time_str.split(':'))
    year, month, day = map(int, date_str.split('-'))

    return datetime(year, month, day, hours, minutes)
