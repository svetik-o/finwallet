import uuid
import logging
import time

logger = logging.getLogger(__name__)

class RequestLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id=request.headers.get("X-Request-ID")or uuid.uuid4().hex[:12]
        request.request_id = request_id

        start_time=time.perf_counter()
        response = self.get_response(request)

        duration_ms=1000*(time.perf_counter()-start_time)

        response["X-Request-ID"] =request_id

        logger.info("request_id=%s method=%s path=%s status=%s duration_ms=%.2f", request_id, request.method, request.path, response.status_code, duration_ms)
        return response

