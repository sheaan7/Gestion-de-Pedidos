import time
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .base_datos import Base, FabricaSesion, inicializar_motor
from .configuracion import obtener_configuracion
from .middleware.trazabilidad import MiddlewareTrazabilidad
from .modulos.auth.enrutador import enrutador_autenticacion
from .modulos.auth.repositorio import RepositorioUsuario
from .modulos.auth.servicio import ServicioAutenticacion
from .modulos.monitoreo.enrutador import enrutador as enrutador_monitoreo
from .modulos.pedidos.enrutador import enrutador as enrutador_pedidos
from .modulos.salud.rutas import enrutador as enrutador_salud

logger = logging.getLogger(__name__)

configuracion = obtener_configuracion()
aplicacion = FastAPI(title=configuracion.nombre_app, version="0.1.0")

aplicacion.add_middleware(
    CORSMiddleware,
    allow_origins=list(configuracion.origenes_cors),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
aplicacion.add_middleware(MiddlewareTrazabilidad)

aplicacion.include_router(enrutador_autenticacion, prefix=configuracion.ruta_api)
aplicacion.include_router(enrutador_pedidos, prefix=configuracion.ruta_api)
aplicacion.include_router(enrutador_salud, prefix=configuracion.ruta_api)
aplicacion.include_router(enrutador_monitoreo, prefix=configuracion.ruta_api)


@aplicacion.get("/healthz")
def healthz() -> dict[str, str]:
    return {"estado": "ok"}


@aplicacion.on_event("startup")
def iniciar_base_datos() -> None:
    max_reintentos = 15
    reintento = 0
    
    while reintento < max_reintentos:
        try:
            logger.info(f"Inicializando base de datos (intento {reintento + 1}/{max_reintentos})")

            motor_bd_instance = inicializar_motor()

            if configuracion.crear_tablas:
                from . import modelos as modelos_app  # noqa: F401

                Base.metadata.create_all(bind=motor_bd_instance)
                sesion = FabricaSesion()
                try:
                    repositorio = RepositorioUsuario(sesion)
                    servicio = ServicioAutenticacion(repositorio, configuracion)
                    servicio.asegurar_admin_predeterminado(
                        configuracion.admin_nombre,
                        configuracion.admin_correo,
                        configuracion.admin_clave,
                    )
                finally:
                    sesion.close()
            
            logger.info("Base de datos inicializada correctamente")
            return
        except Exception as e:
            reintento += 1
            if reintento >= max_reintentos:
                logger.error(f"Failed to initialize database after {max_reintentos} attempts: {e}")
                raise
            
            espera = min(reintento, 5)
            logger.warning(f"Error inicializando BD: {e}. Reintentando en {espera}s...")
            time.sleep(espera)
