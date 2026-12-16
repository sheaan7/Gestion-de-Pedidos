from fastapi import APIRouter, Depends, HTTPException
from .esquemas import FallaSolicitud, RecuperacionSolicitud
from pydantic import BaseModel

from .servicio import estado_monitoreo
from .verificador import obtener_estado_real_nodos
from app.base_datos import gestor_conexion, SessionLocal
from app.modelos.monitoreo import EventoContenedor, EventoFallover
from app.modulos.auth.dependencias import obtener_usuario_actual, requerir_admin


enrutador = APIRouter(prefix="/monitoreo", tags=["monitoreo"])


class ReporteFallo(BaseModel):
    nombre_nodo: str
    detalles: str = ""

@enrutador.get("/estado")
def leer_estado() -> dict[str, object]:
    # Sincronizar estado en memoria con verificación real antes de responder
    estado_real = obtener_estado_real_nodos()
    for servicio in estado_real.get("servicios", []):
        nombre = servicio["nombre"]
        try:
            if servicio["estado"] == "falla":
                estado_monitoreo.repositorio.estado.servicios[nombre].marcar_falla(servicio["detalle"])
            else:
                estado_monitoreo.repositorio.estado.servicios[nombre].recuperar()
        except (KeyError, AttributeError):
            pass
    return estado_monitoreo.obtener_estado()


@enrutador.post("/falla", dependencies=[Depends(requerir_admin)])
def simular_falla(solicitud: FallaSolicitud) -> dict[str, object]:
    estado_monitoreo.registrar_falla(solicitud.servicio, solicitud.detalle)
    return estado_monitoreo.obtener_estado()


@enrutador.post("/recuperar", dependencies=[Depends(requerir_admin)])
def recuperar(solicitud: RecuperacionSolicitud | None = None) -> dict[str, object]:
    estado_monitoreo.recuperar(solicitud.servicio if solicitud else None)
    return estado_monitoreo.obtener_estado()


@enrutador.get("/nodos/salud")
def obtener_salud_nodos():
    return obtener_estado_real_nodos()


@enrutador.get("/eventos")
async def obtener_eventos_fallover(
    usuario = Depends(obtener_usuario_actual),
    limite: int = 50,
    offset: int = 0,
    nodo: str | None = None,
    evento_tipo: str | None = None,
):
    """Lista eventos de contenedores (solo para admin)."""
    if usuario.rol != "admin":
        raise HTTPException(status_code=403, detail="Acceso denegado")
    
    db = SessionLocal()
    try:
        consulta = db.query(EventoContenedor)
        if nodo:
            consulta = consulta.filter(EventoContenedor.nodo == nodo)
        if evento_tipo:
            consulta = consulta.filter(EventoContenedor.evento_tipo == evento_tipo)
        eventos = (
            consulta.order_by(EventoContenedor.timestamp.desc())
            .limit(limite)
            .offset(offset)
            .all()
        )
        
        return {
            "total": consulta.count(),
            "eventos": [evento.a_dict() for evento in eventos]
        }
    finally:
        db.close()


@enrutador.post("/nodos/reportar-fallo")
async def reportar_fallo_nodo(
    reporte: ReporteFallo,
    usuario = Depends(obtener_usuario_actual)
):
    """Permite que frontend reporte fallo detectado"""
    if usuario.rol != "admin":
        raise HTTPException(status_code=403, detail="Acceso denegado")
    
    db = SessionLocal()
    try:
        evento = EventoFallover(
            tipo_evento="NODE_DOWN",
            nombre_nodo=reporte.nombre_nodo,
            detalles=reporte.detalles
        )
        db.add(evento)
        db.commit()
        
        gestor_conexion.reportar_fallo(reporte.nombre_nodo)
        
        return {"mensaje": "Fallo registrado", "evento": evento.a_dict()}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()
