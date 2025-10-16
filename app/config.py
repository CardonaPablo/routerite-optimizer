import os
import logging
from dataclasses import dataclass
from typing import Optional, Dict, Any

# Intentar importar dotenv, si está disponible
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    logging.warning("dotenv no está instalado, las variables de entorno deben estar configuradas manualmente")


def _str_to_bool(value: str) -> bool:
    """Convierte una cadena a booleano."""
    if not value:
        return False
    return value.lower() in ('true', 'yes', '1', 'y', 't')


@dataclass
class Config:
    """Configuración base para el microservicio Flask Optimizer."""
    # Flask Configuration
    SECRET_KEY: str = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    DEBUG: bool = _str_to_bool(os.getenv('DEBUG', 'False'))
    TESTING: bool = _str_to_bool(os.getenv('TESTING', 'False'))
    ENV: str = os.getenv('FLASK_ENV', 'development')

    # Server Configuration
    HOST: str = os.getenv('HOST', '0.0.0.0')
    PORT: int = int(os.getenv('PORT', '5000'))

    # Mapbox Configuration
    MAPBOX_ACCESS_TOKEN: str = os.environ.get('MAPBOX_ACCESS_TOKEN', '')
    MAPBOX_API_URL: str = os.getenv('MAPBOX_API_URL', 'https://api.mapbox.com')
    MAPBOX_TIMEOUT: int = int(os.getenv('MAPBOX_TIMEOUT', '10'))
    MAPBOX_MAX_RETRIES: int = int(os.getenv('MAPBOX_MAX_RETRIES', '2'))

    # Authentication
    API_KEY: str = os.environ.get('API_KEY', '')

    # Optimization Settings
    SOLVER_TIMEOUT_SECONDS: int = int(os.getenv('SOLVER_TIMEOUT_SECONDS', '60'))
    MAX_CANDIDATES: int = int(os.getenv('MAX_CANDIDATES', '50'))
    DEFAULT_ACTIVITIES: int = int(os.getenv('DEFAULT_ACTIVITIES', '5'))
    MIN_ACTIVITIES: int = int(os.getenv('MIN_ACTIVITIES', '3'))
    MAX_ACTIVITIES: int = int(os.getenv('MAX_ACTIVITIES', '7'))

    # Constraints Defaults
    MAX_TRAVEL_TIME_BETWEEN: int = int(os.getenv('MAX_TRAVEL_TIME_BETWEEN', '30'))
    TOTAL_TRAVEL_TIME_BUDGET_RATIO: float = float(os.getenv('TOTAL_TRAVEL_TIME_BUDGET_RATIO', '0.25'))
    MAX_COST_PER_ACTIVITY_RATIO: float = float(os.getenv('MAX_COST_PER_ACTIVITY_RATIO', '0.5'))
    MIN_VISIT_DURATION: int = int(os.getenv('MIN_VISIT_DURATION', '45'))

    # Logging Configuration
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FORMAT: str = os.getenv('LOG_FORMAT', 'json')

    def validate(self) -> None:
        """Valida la configuración y lanza ValueError si es inválida."""
        errors = []

        # Validar tokens y claves requeridas
        if not self.MAPBOX_ACCESS_TOKEN:
            errors.append("MAPBOX_ACCESS_TOKEN no está configurado")
        if not self.API_KEY:
            errors.append("API_KEY no está configurado")

        if not self.MAPBOX_ACCESS_TOKEN.startswith('pk.'):
            errors.append("MAPBOX_ACCESS_TOKEN debe comenzar con 'pk.'")

        if self.MAPBOX_TIMEOUT <= 0:
            errors.append("MAPBOX_TIMEOUT debe ser positivo")

        # Validar rangos numéricos
        if self.SOLVER_TIMEOUT_SECONDS <= 0:
            errors.append(f"SOLVER_TIMEOUT_SECONDS debe ser positivo, valor actual: {self.SOLVER_TIMEOUT_SECONDS}")
        if self.MAX_CANDIDATES <= 0:
            errors.append(f"MAX_CANDIDATES debe ser positivo, valor actual: {self.MAX_CANDIDATES}")
        if not (0 < self.MIN_ACTIVITIES <= self.DEFAULT_ACTIVITIES <= self.MAX_ACTIVITIES):
            errors.append(f"Relación inválida: MIN_ACTIVITIES ({self.MIN_ACTIVITIES}) <= DEFAULT_ACTIVITIES ({self.DEFAULT_ACTIVITIES}) <= MAX_ACTIVITIES ({self.MAX_ACTIVITIES})")
        if not (0 < self.TOTAL_TRAVEL_TIME_BUDGET_RATIO < 1):
            errors.append(f"TOTAL_TRAVEL_TIME_BUDGET_RATIO debe estar entre 0 y 1, valor actual: {self.TOTAL_TRAVEL_TIME_BUDGET_RATIO}")
        if not (0 < self.MAX_COST_PER_ACTIVITY_RATIO < 1):
            errors.append(f"MAX_COST_PER_ACTIVITY_RATIO debe estar entre 0 y 1, valor actual: {self.MAX_COST_PER_ACTIVITY_RATIO}")

        if errors:
            raise ValueError("\n".join(errors))

    def to_dict(self) -> Dict[str, Any]:
        """Convierte la configuración a un diccionario."""
        return {
            # Excluir valores sensibles
            'ENV': self.ENV,
            'DEBUG': self.DEBUG,
            'TESTING': self.TESTING,
            'HOST': self.HOST,
            'PORT': self.PORT,
            'MAPBOX_ACCESS_TOKEN_CONFIGURED': bool(self.MAPBOX_ACCESS_TOKEN),
            'API_KEY_CONFIGURED': bool(self.API_KEY),
            'SOLVER_TIMEOUT_SECONDS': self.SOLVER_TIMEOUT_SECONDS,
            'MAX_CANDIDATES': self.MAX_CANDIDATES,
            'LOG_LEVEL': self.LOG_LEVEL,
        }


def get_config(env: Optional[str] = None) -> Config:
    """
    Crea y retorna la configuración basada en el entorno especificado.

    Args:
        env: El entorno ('development', 'production', 'testing').
             Si es None, se lee de la variable de entorno FLASK_ENV.

    Returns:
        Config: Instancia de configuración validada
    """
    if env is None:
        env = os.getenv('FLASK_ENV', 'development')

    config = Config()

    # Valores específicos para cada entorno
    if env == 'development':
        config.DEBUG = True
    elif env == 'production':
        config.DEBUG = False
        # Asegurar que no se use una clave secreta por defecto en producción
        if config.SECRET_KEY == 'dev-secret-key-change-in-production':
            raise ValueError("SECRET_KEY debe configurarse explícitamente en producción")
    elif env == 'testing':
        config.TESTING = True
        config.DEBUG = True

    # Validar la configuración
    config.validate()

    return config
