import logging
import time
from flask import request, g
from app.middleware.request_tracking import get_request_id

def log_request():
    g.request_start_time = time.time()
    logger = logging.getLogger(__name__)
    logger.info(
        "Request received",
        extra={
            'event': 'request_received',
            'method': request.method,
            'path': request.path,
            'ip': request.remote_addr,
            'request_id': get_request_id(),
            'content_type': request.content_type
        }
    )

def log_response(response):
    start_time = getattr(g, 'request_start_time', None)
    duration_ms = (time.time() - start_time) * 1000 if start_time else -1
    log_level = logging.INFO
    if response.status_code >= 500:
        log_level = logging.ERROR
    elif response.status_code >= 400:
        log_level = logging.WARNING
    logger = logging.getLogger(__name__)
    logger.log(
        log_level,
        "Request completed",
        extra={
            'event': 'request_completed',
            'method': request.method,
            'path': request.path,
            'status_code': response.status_code,
            'duration_ms': round(duration_ms, 2),
            'request_id': get_request_id(),
            'content_length': response.content_length
        }
    )
    return response

def init_request_logger(app):
    @app.before_request
    def before():
        log_request()
    @app.after_request
    def after(response):
        return log_response(response)
    logger = logging.getLogger(__name__)
    logger.info("Request logger middleware registered")

