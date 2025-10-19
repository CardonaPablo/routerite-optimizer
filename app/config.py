# app/config.py - CONFIGURACIÓN

import os
from datetime import timedelta

# Intentar cargar dotenv
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


class Config:
    """Configuración base"""

    # App config
    APP_NAME = 'RouteRite Optimization Service'
    VERSION = '1.0.0'
    DEBUG = False
    TESTING = False
    ENV = 'development'

    # Secret key
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')

    # CORS
    ALLOWED_ORIGINS = os.getenv('ALLOWED_ORIGINS', '*').split(',')

    # OR-Tools config
    ORTOOLS_VERSION = '9.11'
    SOLVER_TIME_LIMIT = int(os.getenv('SOLVER_TIME_LIMIT', '30'))
    SOLVER_TIMEOUT_SECONDS = int(os.getenv('SOLVER_TIMEOUT_SECONDS', '30'))
    PENALTY_BASE_MULTIPLIER = int(os.getenv('PENALTY_BASE_MULTIPLIER', '5000'))
    MAX_RELAXATION_ATTEMPTS = int(os.getenv('MAX_RELAXATION_ATTEMPTS', '3'))

    # Optimization Settings
    MAX_CANDIDATES = int(os.getenv('MAX_CANDIDATES', '50'))
    DEFAULT_ACTIVITIES = int(os.getenv('DEFAULT_ACTIVITIES', '5'))
    MIN_ACTIVITIES = int(os.getenv('MIN_ACTIVITIES', '3'))
    MAX_ACTIVITIES = int(os.getenv('MAX_ACTIVITIES', '7'))

    # Constraints Defaults
    MAX_TRAVEL_TIME_BETWEEN = int(os.getenv('MAX_TRAVEL_TIME_BETWEEN', '30'))
    TOTAL_TRAVEL_TIME_BUDGET_RATIO = float(os.getenv('TOTAL_TRAVEL_TIME_BUDGET_RATIO', '0.25'))
    MAX_COST_PER_ACTIVITY_RATIO = float(os.getenv('MAX_COST_PER_ACTIVITY_RATIO', '0.5'))
    MIN_VISIT_DURATION = int(os.getenv('MIN_VISIT_DURATION', '45'))

    # External services - Mapbox
    MAPBOX_API_KEY = os.getenv('MAPBOX_API_KEY', os.getenv('MAPBOX_ACCESS_TOKEN', ''))
    MAPBOX_ACCESS_TOKEN = os.getenv('MAPBOX_ACCESS_TOKEN', os.getenv('MAPBOX_API_KEY', ''))
    MAPBOX_BASE_URL = os.getenv('MAPBOX_BASE_URL', 'https://api.mapbox.com')
    MAPBOX_API_URL = os.getenv('MAPBOX_API_URL', 'https://api.mapbox.com')
    MAPBOX_TIMEOUT = int(os.getenv('MAPBOX_TIMEOUT', '10'))
    MAPBOX_MAX_RETRIES = int(os.getenv('MAPBOX_MAX_RETRIES', '2'))

    # Authentication
    API_KEY = os.getenv('API_KEY', '')

    # Cache config (en memoria)
    CACHE_TTL = int(os.getenv('CACHE_TTL', '3600'))

    # Rate limiting
    RATE_LIMIT_ENABLED = os.getenv('RATE_LIMIT_ENABLED', 'true').lower() == 'true'
    RATE_LIMIT_PER_MINUTE = int(os.getenv('RATE_LIMIT_PER_MINUTE', '60'))

    # Logging
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FORMAT = os.getenv('LOG_FORMAT', 'text')

    # Request timeout
    REQUEST_TIMEOUT = int(os.getenv('REQUEST_TIMEOUT', '35'))

    # Server Configuration
    HOST = os.getenv('HOST', '0.0.0.0')
    PORT = int(os.getenv('PORT', '8000'))


class DevelopmentConfig(Config):
    """Configuración para desarrollo"""
    DEBUG = True
    LOG_LEVEL = 'DEBUG'
    TESTING = False
    ENV = 'development'


class TestingConfig(Config):
    """Configuración para testing"""
    TESTING = True
    DEBUG = True
    ENV = 'testing'
    # Timeouts más cortos para tests
    SOLVER_TIME_LIMIT = 5
    SOLVER_TIMEOUT_SECONDS = 5
    REQUEST_TIMEOUT = 10


class ProductionConfig(Config):
    """Configuración para producción"""
    DEBUG = False
    TESTING = False
    ENV = 'production'
    LOG_LEVEL = 'WARNING'
    # Valores más restrictivos en producción
    RATE_LIMIT_PER_MINUTE = 30
    SOLVER_TIME_LIMIT = 25
    SOLVER_TIMEOUT_SECONDS = 25


config_by_name = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}


def get_config(config_name='development'):
    """
    Obtiene la configuración según el nombre del ambiente

    Args:
        config_name: Nombre del ambiente

    Returns:
        Clase de configuración
    """
    return config_by_name.get(config_name, config_by_name['default'])
