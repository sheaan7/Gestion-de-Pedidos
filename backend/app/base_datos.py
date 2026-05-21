from sqlalchemy.exc import DisconnectionError, OperationalError
from sqlalchemy.orm import declarative_base, sessionmaker
from app.servicios.gestor_conexion import GestorConexionMySQL
from .configuracion import obtener_configuracion


def construir_nodos_mysql(cadenas_conexion: tuple[str, ...]) -> dict[str, str]:
    return {
        f"nodo-{indice}": cadena_conexion
        for indice, cadena_conexion in enumerate(cadenas_conexion, start=1)
    }


NODOS_MYSQL = construir_nodos_mysql(obtener_configuracion().cadenas_conexion_bd)
gestor_conexion = GestorConexionMySQL(nodos=NODOS_MYSQL)

Base = declarative_base()

# motor_bd se usa solo para create_all en startup; las sesiones usan gestor_conexion directamente
motor_bd = None


def _crear_fabrica(engine):
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def crear_sesion_bd():
    try:
        engine = gestor_conexion.obtener_engine()
    except RuntimeError as e:
        raise RuntimeError(f"No hay nodos de base de datos disponibles: {e}") from e
    return _crear_fabrica(engine)()


def inicializar_motor():
    global motor_bd
    motor_bd = gestor_conexion.obtener_engine()
    return motor_bd


SessionLocal = crear_sesion_bd
FabricaSesion = crear_sesion_bd


def obtener_sesion_bd():
    from fastapi import HTTPException
    try:
        engine = gestor_conexion.obtener_engine()
    except RuntimeError:
        raise HTTPException(status_code=503, detail="Base de datos no disponible temporalmente")
    db = _crear_fabrica(engine)()
    try:
        yield db
    except (OperationalError, DisconnectionError):
        db.rollback()
        gestor_conexion.invalidar_engine()
        raise HTTPException(status_code=503, detail="Base de datos no disponible temporalmente")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def inicializar_base_datos():
    from app.modulos.auth.modelos import Usuario  # noqa: F401
    from app.modulos.pedidos.modelos import Pedido, DetallePedido  # noqa: F401
    from app.modelos.monitoreo import EventoFallover  # noqa: F401

    if motor_bd is None:
        raise RuntimeError("Database engine not initialized")

    Base.metadata.create_all(bind=motor_bd)
