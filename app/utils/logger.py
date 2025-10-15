import logging
import sys
import datetime
from typing import Optional, Dict, Any, Union

try:
    from pythonjsonlogger import jsonlogger
except ImportError:
    # Mensaje de advertencia, pero continuará con el logger estándar
    print("ADVERTENCIA: pythonjsonlogger no está instalado. Se usará el formato de registro estándar.")
    jsonlogger = None


def setup_logger(name: str = 'flask-optimizer', 
                 level: str = 'INFO',
                 json_format: bool = True) -> logging.Logger:
    """
    Configura y devuelve un logger con la configuración especificada.
    
    Args:
        name: Nombre del logger
        level: Nivel de logging (DEBUG, INFO, WARNING, ERROR)
        json_format: Si es True, usa formato JSON para los logs
        
    Returns:
        Logger configurado
    """
    # Convertir nivel de string a constante de logging
    numeric_level = getattr(logging, level.upper(), None)
    if not isinstance(numeric_level, int):
        raise ValueError(f"Nivel de log inválido: {level}")
    
    # Obtener logger y configurar nivel
    logger = logging.getLogger(name)
    logger.setLevel(numeric_level)
    logger.handlers.clear()  # Limpiar handlers existentes para evitar duplicados
    
    # Crear handler para stdout
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(numeric_level)
    
    # Configurar formatter según el formato deseado
    if json_format and jsonlogger:
        # Formato JSON usando python-json-logger
        # Asegurarse de incluir levelname en el formato para que esté disponible para rename_fields
        formatter = jsonlogger.JsonFormatter(
            '%(asctime)s %(levelname)s %(name)s %(message)s %(module)s %(funcName)s %(lineno)d %(exc_info)s',
            rename_fields={
                'levelname': 'level',
                'asctime': 'timestamp'
            },
            json_default=lambda obj: str(obj),
        )
        # Custom timestamp format
        formatter.default_time_format = '%Y-%m-%dT%H:%M:%S'
        formatter.default_msec_format = '%s.%03dZ'
    else:
        # Formato estándar
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%dT%H:%M:%S.%03dZ'
        )
    
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    # Reducir verbosidad de librerías externas
    for module in ['urllib3', 'requests']:
        logging.getLogger(module).setLevel(logging.WARNING)
    
    return logger


def log_request(logger: logging.Logger, 
                method: str, 
                path: str,
                request_id: str,
                ip_address: str) -> None:
    """
    Registra una solicitud HTTP entrante.
    
    Args:
        logger: El logger configurado
        method: Método HTTP (GET, POST, etc.)
        path: Ruta de la solicitud
        request_id: ID único de la solicitud
        ip_address: Dirección IP del cliente
    """
    logger.info(
        "Request received",
        extra={
            "method": method,
            "path": path,
            "request_id": request_id,
            "ip_address": ip_address,
            "timestamp_start": datetime.datetime.utcnow().isoformat()
        }
    )


def log_response(logger: logging.Logger,
                 method: str,
                 path: str,
                 request_id: str,
                 status_code: int,
                 duration_ms: float) -> None:
    """
    Registra una respuesta HTTP saliente.
    
    Args:
        logger: El logger configurado
        method: Método HTTP de la solicitud original
        path: Ruta de la solicitud original
        request_id: ID único de la solicitud
        status_code: Código de estado HTTP
        duration_ms: Duración en milisegundos
    """
    log_func = logger.info if status_code < 400 else logger.error
    
    log_func(
        "Response sent",
        extra={
            "method": method,
            "path": path,
            "request_id": request_id,
            "status_code": status_code,
            "duration_ms": duration_ms
        }
    )


def log_service_call(logger: logging.Logger,
                     service_name: str,
                     operation: str,
                     duration_ms: float,
                     success: bool,
                     details: Optional[Dict[str, Any]] = None) -> None:
    """
    Registra una llamada a un servicio externo.
    
    Args:
        logger: El logger configurado
        service_name: Nombre del servicio (ej: "mapbox")
        operation: Operación realizada (ej: "directions")
        duration_ms: Duración en milisegundos
        success: True si la llamada fue exitosa
        details: Detalles adicionales (opcional)
    """
    extra = {
        "service": service_name,
        "operation": operation,
        "duration_ms": duration_ms,
        "success": success
    }
    
    if details:
        extra.update(details)
        
    logger.debug(
        f"External service call to {service_name}/{operation}",
        extra=extra
    )


def log_optimization(logger: logging.Logger,
                     request_id: str,
                     candidates: int,
                     selected: int,
                     solve_time: float,
                     status: str,
                     details: Optional[Dict[str, Any]] = None) -> None:
    """
    Registra un resultado de optimización.
    
    Args:
        logger: El logger configurado
        request_id: ID único de la solicitud
        candidates: Número de candidatos considerados
        selected: Número de candidatos seleccionados
        solve_time: Tiempo de resolución en segundos
        status: Estado de la optimización (success, timeout, error, etc.)
        details: Detalles adicionales (opcional)
    """
    extra = {
        "request_id": request_id,
        "candidates_count": candidates,
        "selected_count": selected,
        "solve_time_seconds": solve_time,
        "status": status
    }
    
    if details:
        extra.update(details)
        
    logger.info(
        f"Optimization completed with status: {status}",
        extra=extra
    )
