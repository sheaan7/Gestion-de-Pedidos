import pytest
from datetime import datetime
from app.modelos.monitoreo import EventoContenedor, EventoFallover

def test_evento_fallover_creacion():
    """Debe crear evento con timestamp automático"""
    evento = EventoFallover(
        tipo_evento="NODE_DOWN",
        nombre_nodo="nodo-2",
        detalles="Connection refused on port 3306"
    )
    
    assert evento.tipo_evento == "NODE_DOWN"
    assert evento.nombre_nodo == "nodo-2"
    assert isinstance(evento.timestamp, datetime)
    assert evento.detalles == "Connection refused on port 3306"

def test_evento_fallover_node_up():
    """Debe soportar evento NODE_UP"""
    evento = EventoFallover(
        tipo_evento="NODE_UP",
        nombre_nodo="nodo-1",
        detalles="Recovered after 45 seconds"
    )
    
    assert evento.tipo_evento == "NODE_UP"

def test_evento_fallover_serializacion():
    """Debe convertirse a dict para JSON"""
    evento = EventoFallover(
        tipo_evento="NODE_DOWN",
        nombre_nodo="nodo-3",
        detalles="Timeout"
    )
    
    evento_dict = evento.a_dict()
    assert "timestamp" in evento_dict
    assert evento_dict["tipo_evento"] == "NODE_DOWN"


def test_evento_contenedor_serializacion():
    evento = EventoContenedor(
        nodo="backend-nodo-1",
        evento_tipo="request_ok",
        descripcion="GET /api/salud",
        latencia_ms=120,
        nodo_fallback="mysql-nodo-2",
        request_id="req-123",
    )

    evento_dict = evento.a_dict()
    assert evento_dict["nodo"] == "backend-nodo-1"
    assert evento_dict["evento_tipo"] == "request_ok"
    assert evento_dict["latencia_ms"] == 120
    assert evento_dict["request_id"] == "req-123"
