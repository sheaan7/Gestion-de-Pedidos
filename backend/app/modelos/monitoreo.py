from sqlalchemy import Column, String, DateTime, Integer, Text
from datetime import datetime
from typing import Dict, Any

from app.base_datos import Base

class EventoFallover(Base):
    __tablename__ = "eventos_fallover"
    
    id = Column(Integer, primary_key=True)
    tipo_evento = Column(String(20), nullable=False)
    nombre_nodo = Column(String(50), nullable=False)
    detalles = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    def __init__(self, tipo_evento: str, nombre_nodo: str, detalles: str = None):
        self.tipo_evento = tipo_evento
        self.nombre_nodo = nombre_nodo
        self.detalles = detalles
        self.timestamp = datetime.utcnow()
    
    def a_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "tipo_evento": self.tipo_evento,
            "nombre_nodo": self.nombre_nodo,
            "detalles": self.detalles,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None
        }


class EventoContenedor(Base):
    __tablename__ = "eventos_contenedores"

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    nodo = Column(String(50), nullable=False)
    evento_tipo = Column(String(50), nullable=False)
    descripcion = Column(Text, nullable=True)
    latencia_ms = Column(Integer, nullable=True)
    stack_trace = Column(Text, nullable=True)
    nodo_fallback = Column(String(50), nullable=True)
    request_id = Column(String(36), nullable=True)
    uptime_nodo_ms = Column(Integer, nullable=True)

    def __init__(
        self,
        nodo: str,
        evento_tipo: str,
        descripcion: str | None = None,
        latencia_ms: int | None = None,
        stack_trace: str | None = None,
        nodo_fallback: str | None = None,
        request_id: str | None = None,
        uptime_nodo_ms: int | None = None,
    ):
        self.timestamp = datetime.utcnow()
        self.nodo = nodo
        self.evento_tipo = evento_tipo
        self.descripcion = descripcion
        self.latencia_ms = latencia_ms
        self.stack_trace = stack_trace
        self.nodo_fallback = nodo_fallback
        self.request_id = request_id
        self.uptime_nodo_ms = uptime_nodo_ms

    def a_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "nodo": self.nodo,
            "evento_tipo": self.evento_tipo,
            "descripcion": self.descripcion,
            "latencia_ms": self.latencia_ms,
            "stack_trace": self.stack_trace,
            "nodo_fallback": self.nodo_fallback,
            "request_id": self.request_id,
            "uptime_nodo_ms": self.uptime_nodo_ms,
        }
