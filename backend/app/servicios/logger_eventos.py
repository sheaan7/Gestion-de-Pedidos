import logging

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.modelos.monitoreo import EventoContenedor

logger = logging.getLogger(__name__)


def registrar_evento_contenedor(
    sesion: Session,
    nodo: str,
    evento_tipo: str,
    descripcion: str | None = None,
    latencia_ms: int | None = None,
    stack_trace: str | None = None,
    nodo_fallback: str | None = None,
    request_id: str | None = None,
    uptime_nodo_ms: int | None = None,
) -> EventoContenedor:
    evento = EventoContenedor(
        nodo=nodo,
        evento_tipo=evento_tipo,
        descripcion=descripcion,
        latencia_ms=latencia_ms,
        stack_trace=stack_trace,
        nodo_fallback=nodo_fallback,
        request_id=request_id,
        uptime_nodo_ms=uptime_nodo_ms,
    )
    sesion.add(evento)
    try:
        sesion.commit()
    except SQLAlchemyError:
        sesion.rollback()
        logger.exception("No se pudo registrar evento de contenedor")
        raise
    sesion.refresh(evento)
    return evento
