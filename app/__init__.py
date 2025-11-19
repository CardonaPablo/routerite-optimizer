import os
import logging
import time
from datetime import datetime, timezone
from flask import Flask, jsonify, request
from flask_cors import CORS

from app.config import config_by_name
from app.extensions import init_extensions
from app.middleware.error_handlers import register_error_handlers
from app.blueprints import health_bp, optimization_bp, status_bp, compatibility_bp


def create_app(config_name=None):
    """
    Application Factory para Flask

    Args:
        config_name: 'development', 'testing', 'production'
                    Si es None, se lee de FLASK_ENV

    Returns:
        Flask app configurada
    """

    app = Flask(__name__)

    # 1. Determinar configuración
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'development')

    # 2. Cargar configuración
    app.config.from_object(config_by_name.get(config_name, config_by_name['development']))

    # 3. Configurar logging
    configure_logging(app)

    # 4. Inicializar extensiones
    init_extensions(app)

    # 5. Configurar CORS
    CORS(app, resources={
        r"/api/*": {
            "origins": app.config['ALLOWED_ORIGINS'],
            "methods": ["GET", "POST", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization", "X-API-Key", "X-Request-ID"]
        }
    })

    # 6. Registrar blueprints
    register_blueprints(app)

    # 7. Registrar error handlers
    register_error_handlers(app)

    # 8. Registrar middleware
    register_middleware(app)

    # 9. Root endpoint
    @app.route('/')
    def index():
        return jsonify({
            'service': 'RouteRite Optimization Service',
            'version': app.config.get('VERSION', '1.0.0'),
            'status': 'running',
            'endpoints': {
                'health': '/api/v1/health',
                'optimization': '/api/v1/optimization',
                'status': '/api/v1/status'
            }
        })

    # Legacy health endpoint (compatibilidad)
    @app.route('/health')
    def legacy_health():
        return jsonify({
            'status': 'healthy',
            'message': 'Use /api/v1/health for detailed health check'
        })

    # New quick liveness/readiness endpoint for container orchestrators
    @app.route('/healthz')
    def healthz():
        """
        Simple health endpoint compatible with many orchestrators.
        Returns 200 if the app process is alive. It is intentionally lightweight
        (does not perform heavy dependency checks).
        """
        return jsonify({
            'status': 'healthy',
            'service': 'RouteRite Optimization Service',
            'version': app.config.get('VERSION', '1.0.0'),
            'timestamp': datetime.now(timezone.utc).isoformat()
        }), 200

    # 10. Logging de startup
    app.logger.info('🚀 RouteRite Optimization Service started')
    app.logger.info(f'Environment: {config_name}')
    app.logger.info(f'Debug mode: {app.debug}')

    # Log de variables de entorno críticas (sin exponer valores sensibles completos)
    app.logger.info('=== Environment Variables Status ===')

    mapbox_token = app.config.get('MAPBOX_ACCESS_TOKEN', '')
    if mapbox_token:
        app.logger.info(f'MAPBOX_ACCESS_TOKEN: Loaded (starts with: {mapbox_token[:10]}...)')
    else:
        app.logger.warning('MAPBOX_ACCESS_TOKEN: NOT SET')

    mapbox_key = app.config.get('MAPBOX_API_KEY', '')
    if mapbox_key:
        app.logger.info(f'MAPBOX_API_KEY: Loaded (starts with: {mapbox_key[:10]}...)')
    else:
        app.logger.warning('MAPBOX_API_KEY: NOT SET')

    app.logger.info(f'MAPBOX_BASE_URL: {app.config.get("MAPBOX_BASE_URL", "NOT SET")}')
    app.logger.info(f'MAPBOX_TIMEOUT: {app.config.get("MAPBOX_TIMEOUT", "NOT SET")}')
    app.logger.info(f'LOG_LEVEL: {app.config.get("LOG_LEVEL", "NOT SET")}')
    app.logger.info(f'SOLVER_TIMEOUT_SECONDS: {app.config.get("SOLVER_TIMEOUT_SECONDS", "NOT SET")}')
    app.logger.info(f'MAX_CANDIDATES: {app.config.get("MAX_CANDIDATES", "NOT SET")}')
    app.logger.info(f'PORT: {app.config.get("PORT", "NOT SET")}')
    app.logger.info(f'HOST: {app.config.get("HOST", "NOT SET")}')
    app.logger.info('===================================')

    return app


def configure_logging(app):
    """Configura logging de la aplicación"""

    log_level = getattr(logging, app.config.get('LOG_LEVEL', 'INFO').upper())

    # Formato de logs
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Handler para consola
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)

    # Configurar logger de Flask
    app.logger.setLevel(log_level)
    app.logger.handlers.clear()
    app.logger.addHandler(console_handler)

    # Configurar logger raíz para que todos los módulos de app.* usen esta config
    root_logger = logging.getLogger('app')
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)
    root_logger.propagate = False

    # Configurar logger de werkzeug (menos verbose)
    logging.getLogger('werkzeug').setLevel(logging.WARNING)


def register_blueprints(app):
    """Registra todos los blueprints"""

    # Health check blueprint
    app.register_blueprint(health_bp, url_prefix='/api/v1/health')

    # Optimization blueprint (endpoint principal)
    app.register_blueprint(optimization_bp, url_prefix='/api/v1/optimization')

    # Status blueprint (para consultar estado de jobs)
    app.register_blueprint(status_bp, url_prefix='/api/v1/status')

    # Compatibility blueprint (formato legacy/externo)
    app.register_blueprint(compatibility_bp, url_prefix='/api/v1/compat')

    app.logger.info('✅ Blueprints registered successfully')


def register_middleware(app):
    """Registra middleware personalizado"""

    @app.before_request
    def before_request():
        """Ejecuta antes de cada request"""
        # Guardar tiempo de inicio
        request.start_time = time.time()

        # Log request
        app.logger.debug(f'Request: {request.method} {request.path}')

    @app.after_request
    def after_request(response):
        """Ejecuta después de cada request"""
        # Calcular tiempo de procesamiento
        if hasattr(request, 'start_time'):
            process_time = time.time() - request.start_time
            response.headers['X-Process-Time'] = f'{process_time:.4f}'

            # Log response
            app.logger.debug(
                f'Response: {response.status_code} - '
                f'Time: {process_time:.4f}s'
            )

        return response

    app.logger.info('✅ Middleware registered successfully')
