"""
Utilidades para la validación de datos en el optimizador de rutas.
Proporciona funciones reutilizables para validaciones comunes.
"""
import re
import uuid
import logging
from datetime import datetime
from typing import Tuple


logger = logging.getLogger('flask-optimizer')

# Lista de algunos códigos de moneda válidos ISO 4217
VALID_CURRENCY_CODES = {
    'MXN', 'USD', 'EUR', 'CAD', 'GBP', 'JPY', 'AUD', 'CHF', 'CNY',
    'HKD', 'NZD', 'SEK', 'KRW', 'SGD', 'NOK', 'INR', 'BRL', 'RUB',
    'ZAR', 'DKK', 'PLN', 'TWD', 'THB', 'IDR', 'CZK', 'AED', 'CLP',
    'COP', 'ARS'
}


def validate_uuid(value: str) -> bool:
    """
    Valida que un string sea un UUID válido.

    Args:
        value: El string a validar

    Returns:
        bool: True si es un UUID válido, False en caso contrario
    """
    try:
        uuid_obj = uuid.UUID(value)
        # Verificar que la conversión a string produce el mismo resultado
        return str(uuid_obj) == value
    except (ValueError, AttributeError, TypeError):
        logger.debug(f"UUID inválido: {value}")
        return False


def validate_iso_timestamp(value: str) -> bool:
    """
    Valida que un string tenga formato de timestamp ISO 8601.

    Args:
        value: El string a validar

    Returns:
        bool: True si el formato es válido, False en caso contrario
    """
    try:
        # Manejar la 'Z' final (zona horaria UTC)
        if isinstance(value, str):
            value = value.replace('Z', '+00:00')
        datetime.fromisoformat(value)
        return True
    except (ValueError, AttributeError, TypeError):
        logger.debug(f"Timestamp ISO inválido: {value}")
        return False


def validate_date_format(value: str) -> bool:
    """
    Valida que un string tenga formato de fecha "YYYY-MM-DD".

    Args:
        value: El string a validar

    Returns:
        bool: True si el formato es válido, False en caso contrario
    """
    try:
        if not isinstance(value, str):
            return False
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        logger.debug(f"Formato de fecha inválido: {value}")
        return False


def validate_currency_code(value: str) -> bool:
    """
    Valida que un string sea un código de moneda ISO 4217 válido (3 letras).

    Args:
        value: El código de moneda a validar

    Returns:
        bool: True si es un código de moneda válido, False en caso contrario
    """
    if not isinstance(value, str):
        return False

    # Verificar formato (3 letras mayúsculas)
    if not re.match(r'^[A-Z]{3}$', value):
        logger.debug(f"Formato de código de moneda inválido: {value}")
        return False

    # Verificar que está en la lista de códigos válidos
    if value not in VALID_CURRENCY_CODES:
        logger.debug(f"Código de moneda no reconocido: {value}")
        return False

    return True


def validate_url(value: str) -> bool:
    """
    Valida que un string sea una URL válida.

    Args:
        value: El string a validar

    Returns:
        bool: True si es una URL válida, False en caso contrario
    """
    if not isinstance(value, str):
        return False

    # Validación básica: debe comenzar con http:// o https://
    if not value.startswith(('http://', 'https://')):
        logger.debug(f"URL inválida: {value}")
        return False

    # Validación más completa (opcional)
    try:
        # Si está disponible, usar la librería validators
        import validators
        return validators.url(value)
    except ImportError:
        # Validación básica con regex si validators no está disponible
        url_pattern = re.compile(
            r'^https?://'  # http:// o https://
            r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+(?:[A-Z]{2,6}\.?|[A-Z0-9-]{2,}\.?)|'  # dominio
            r'localhost|'  # localhost
            r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # IPv4
            r'(?::\d+)?'  # puerto opcional
            r'(?:/?|[/?]\S+)$', re.IGNORECASE)
        return bool(url_pattern.match(value))


def validate_coordinates(lat: float, lng: float) -> bool:
    """
    Valida que las coordenadas estén en rangos válidos y no sean (0, 0).

    Args:
        lat: Latitud en grados decimales
        lng: Longitud en grados decimales

    Returns:
        bool: True si las coordenadas son válidas, False en caso contrario
    """
    try:
        # Verificar tipos
        if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)):
            return False

        # Verificar rangos
        if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
            logger.debug(f"Coordenadas fuera de rango: ({lat}, {lng})")
            return False

        # Verificar que no son (0, 0) exactamente
        if abs(lat) < 1e-10 and abs(lng) < 1e-10:
            logger.debug("Coordenadas (0, 0) no son válidas")
            return False

        return True
    except Exception as e:
        logger.debug(f"Error al validar coordenadas: {e}")
        return False
