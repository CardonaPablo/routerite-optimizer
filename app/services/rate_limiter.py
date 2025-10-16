"""Rate limiter para APIs externas."""

import time
import threading
from functools import wraps
from collections import deque


class RateLimiter:
    """Simple rate limiter usando sliding window."""

    def __init__(self, max_calls: int, period_seconds: int):
        """
        Inicializar rate limiter.

        Args:
            max_calls: Número máximo de llamadas
            period_seconds: Período de tiempo en segundos
        """
        self.max_calls = max_calls
        self.period = period_seconds
        self.calls = deque()
        self.lock = threading.Lock()

    def __call__(self, func):
        """Decorador para rate limiting."""
        @wraps(func)
        def wrapper(*args, **kwargs):
            with self.lock:
                now = time.time()

                # Remover llamadas antiguas
                while self.calls and self.calls[0] < now - self.period:
                    self.calls.popleft()

                # Verificar si excedemos límite
                if len(self.calls) >= self.max_calls:
                    sleep_time = self.period - (now - self.calls[0])
                    if sleep_time > 0:
                        time.sleep(sleep_time)
                        # Limpiar después de esperar
                        while self.calls and self.calls[0] < time.time() - self.period:
                            self.calls.popleft()

                # Registrar llamada
                self.calls.append(time.time())

            return func(*args, **kwargs)

        return wrapper


# Rate limiter para Mapbox (600 calls por minuto)
mapbox_rate_limiter = RateLimiter(max_calls=100, period_seconds=60)
