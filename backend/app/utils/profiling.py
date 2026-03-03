"""
Profiling middleware and utilities for performance monitoring.

Logs wall-clock time for every HTTP request and provides a ``@profile_step``
decorator for fine-grained instrumentation of backend functions.
"""

import functools
import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger("profiling")


class ProfilingMiddleware(BaseHTTPMiddleware):
    """Log elapsed time for every HTTP request."""

    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        logger.info(
            "⏱ %s %s → %d (%.3fs)",
            request.method,
            request.url.path,
            response.status_code,
            elapsed,
        )
        return response


def profile_step(step_name: str):
    """
    Decorator that logs execution time of a function.

    Works for both sync and async functions.

    Usage::

        @profile_step("Risk scoring")
        def compute_risk_score(...):
            ...
    """

    def decorator(fn):
        if _is_coroutine_function(fn):

            @functools.wraps(fn)
            async def async_wrapper(*args, **kwargs):
                t0 = time.perf_counter()
                result = await fn(*args, **kwargs)
                elapsed = time.perf_counter() - t0
                logger.info("  ⏱ %s → %.3fs", step_name, elapsed)
                return result

            return async_wrapper
        else:

            @functools.wraps(fn)
            def sync_wrapper(*args, **kwargs):
                t0 = time.perf_counter()
                result = fn(*args, **kwargs)
                elapsed = time.perf_counter() - t0
                logger.info("  ⏱ %s → %.3fs", step_name, elapsed)
                return result

            return sync_wrapper

    return decorator


def _is_coroutine_function(fn):
    import asyncio

    return asyncio.iscoroutinefunction(fn)
