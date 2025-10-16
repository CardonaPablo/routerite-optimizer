import os
import logging
from datetime import datetime
from flask import Flask, jsonify
from flask_cors import CORS

from app.config import get_config
from app.utils.logger import setup_logger


def create_app(config_name=None):
    """
    Función Application Factory para crear y configurar la aplicación Flask.

    Args:
        config_name: Nombre del entorno de configuración ('development', 'production', 'testing')
                   Si es None, se lee de la variable de entorno FLASK_ENV

    Returns:
        Flask: La aplicación Flask configurada
    """
    # Crear instancia de Flask
    app = Flask(__name__)

    # Determinar el entorno si no se especifica
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'development')

    # Cargar configuración
    config = get_config(config_name)

    # Aplicar configuración a Flask
    app.config['SECRET_KEY'] = config.SECRET_KEY
    app.config['DEBUG'] = config.DEBUG
    app.config['TESTING'] = config.TESTING
    app.config['ENV'] = config.ENV

    # Guardar la configuración completa para acceso en otros módulos
    app.config['APP_CONFIG'] = config

    # Configurar CORS
    cors_origins = ['*'] if config.DEBUG else [os.getenv('FRONTEND_URL', '')]
    CORS(app,
         origins=cors_origins,
         methods=['GET', 'POST', 'OPTIONS'],
         allow_headers=['Content-Type', 'X-API-Key', 'X-Request-ID'])

    # Configurar logging
    logger = setup_logger(
        name='flask-optimizer',
        level=config.LOG_LEVEL,
        json_format=(config.LOG_FORMAT.lower() == 'json')
    )

    # Registrar blueprints
    # Nota: Estos blueprints serán implementados en fases posteriores
    # from app.routes.health import health_bp
    # from app.routes.optimization import optimization_bp
    # app.register_blueprint(health_bp, url_prefix='/health')
    # app.register_blueprint(optimization_bp, url_prefix='/optimize-itinerary')

    # Registrar middleware en orden correcto
    from app.middleware.request_tracking import init_request_tracking
    from app.middleware.request_logger import init_request_logger
    from app.middleware.auth import init_auth_middleware
    from app.middleware.error_handler import init_error_handlers
    from app.middleware.response_formatter import format_json_response

    init_request_tracking(app)
    init_request_logger(app)
    init_auth_middleware(app)
    init_error_handlers(app)

    @app.after_request
    def ensure_json_headers(response):
        return format_json_response(response)

    logger.info("All middleware registered successfully")

    # Health check básico
    @app.route('/health', methods=['GET'])
    def health_check():
        return jsonify({
            'status': 'healthy',
            'service': 'flask-optimizer',
            'version': '1.0.0',
            'timestamp': datetime.utcnow().isoformat()
        })

    # Log de configuración de inicio
    logger.info(
        "Flask optimizer application created",
        extra={
            'environment': config.ENV,
            'debug': config.DEBUG,
            'solver_timeout': config.SOLVER_TIMEOUT_SECONDS,
            'max_candidates': config.MAX_CANDIDATES,
        }
    )

    return app
