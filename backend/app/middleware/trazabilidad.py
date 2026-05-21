import logging
from os import getenv
from time import perf_counter
from uuid import uuid4

from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.base_datos import FabricaSesion, gestor_conexion
from app.servicios.logger_eventos import registrar_evento_contenedor

logger = logging.getLogger(__name__)


class MiddlewareTrazabilidad(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        inicio = perf_counter()
        request_id = request.headers.get("X-Request-ID", "").strip() or str(uuid4())
        nodo_backend = getenv("NOMBRE_NODO", "backend-desconocido").strip() or "backend-desconocido"
        request.state.request_id = request_id

        respuesta = await call_next(request)
        tipo_evento = "request_error" if respuesta.status_code >= 500 else "request_ok"
        descripcion = f"{request.method} {request.url.path}"

        latencia_ms = int((perf_counter() - inicio) * 1000)
        nodo_bd = gestor_conexion.obtener_nodo_activo() or "sin-seleccion"

        respuesta.headers["X-Backend-Node"] = nodo_backend
        respuesta.headers["X-DB-Node"] = nodo_bd
        respuesta.headers["X-Response-Time-Ms"] = str(latencia_ms)
        respuesta.headers["X-Request-ID"] = request_id

        try:
            sesion = FabricaSesion()
        except Exception:
            logger.debug("Base de datos no disponible; no se registra evento de trazabilidad")
            return respuesta

        try:
            registrar_evento_contenedor(
                sesion=sesion,
                nodo=nodo_backend,
                evento_tipo=tipo_evento,
                descripcion=descripcion,
                latencia_ms=latencia_ms,
                nodo_fallback=nodo_bd if nodo_bd != "sin-seleccion" else None,
                request_id=request_id,
            )
        except SQLAlchemyError:
            logger.warning("No se pudo persistir el evento de trazabilidad")
        finally:
            sesion.close()

        return respuesta
