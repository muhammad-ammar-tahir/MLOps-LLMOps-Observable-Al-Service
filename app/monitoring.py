"""Collect only bounded route metadata and validated text lengths."""

import json
import logging
from time import perf_counter_ns
from uuid import uuid4

from fastapi.responses import JSONResponse

logger = logging.getLogger("ticket_router.requests")
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())
logger.setLevel(logging.INFO)
logger.propagate = False


def log_record(record):
    logger.info(json.dumps(record))


def install_monitor(api, version, record_request):
    @api.middleware("http")
    async def monitor(request, call_next):
        start = perf_counter_ns()
        request_id = uuid4().hex
        try:
            response = await call_next(request)
        except Exception:
            # Never include exception messages or user input in the error response.
            response = JSONResponse({"detail": "Internal server error"}, status_code=500)
        elapsed_ms = (perf_counter_ns() - start) / 1_000_000
        response.headers["X-Request-ID"] = request_id
        # Route templates exclude query strings and arbitrary unmatched path segments.
        record_request({
            "request_id": request_id,
            "model_version": version,
            "method": request.method,
            "path": getattr(request.scope.get("route"), "path", "<unmatched>"),
            "status": response.status_code,
            "elapsed_ms": elapsed_ms,
            "text_length": getattr(request.state, "text_length", None),
        })
        return response
