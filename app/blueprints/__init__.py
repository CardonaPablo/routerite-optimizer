# app/blueprints/__init__.py

"""
Blueprints de la aplicación Flask
"""

from app.blueprints.health import health_bp
from app.blueprints.optimization import optimization_bp
from app.blueprints.status import status_bp
from app.blueprints.compatibility import compatibility_bp

__all__ = ['health_bp', 'optimization_bp', 'status_bp', 'compatibility_bp']
