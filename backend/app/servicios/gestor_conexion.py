from datetime import datetime, timedelta
from enum import Enum
from typing import Dict
import logging

from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import QueuePool, StaticPool

logger = logging.getLogger(__name__)


class EstadoNodo(Enum):
    SANO = "sano"
    CAIDO = "caído"
    TESTING = "testing"


class GestorConexionMySQL:
    def __init__(self, nodos: Dict[str, str], intervalo_reintento: int = 30):
        self.nodos = {
            nombre: self._normalizar_cadena_conexion(cadena_conexion)
            for nombre, cadena_conexion in nodos.items()
        }
        self.intervalo_reintento = intervalo_reintento
        self.estado_nodos = {nombre: EstadoNodo.SANO for nombre in nodos}
        self.timestamp_fallo = {}
        self.indice_rotacion = 0
        self.engines = {}
        self.engine = None
        self.nodo_activo = None

    def _normalizar_cadena_conexion(self, cadena_conexion: str) -> str:
        if cadena_conexion.startswith("mysql://"):
            return cadena_conexion.replace("mysql://", "mysql+pymysql://", 1)
        return cadena_conexion

    def _crear_engine_para_nodo(self, nombre: str):
        cadena_conexion = self.nodos[nombre]
        connect_args = {}
        poolclass = QueuePool
        pool_pre_ping = True
        opciones_engine = {
            "poolclass": poolclass,
            "pool_pre_ping": pool_pre_ping,
            "connect_args": connect_args,
            "echo": False,
        }
        if cadena_conexion.startswith("mysql"):
            connect_args = {
                "connect_timeout": 0.5,
                "read_timeout": 2,
                "write_timeout": 2,
            }
            opciones_engine["pool_size"] = 20
            opciones_engine["max_overflow"] = 10
            opciones_engine["pool_recycle"] = 3600
        elif cadena_conexion.startswith("sqlite"):
            connect_args = {"check_same_thread": False}
            poolclass = StaticPool
            pool_pre_ping = False
            opciones_engine.pop("poolclass")
            opciones_engine.pop("pool_pre_ping")
            opciones_engine["poolclass"] = poolclass
            opciones_engine["pool_pre_ping"] = pool_pre_ping
        else:
            opciones_engine["pool_size"] = 5
            opciones_engine["max_overflow"] = 10
            opciones_engine["pool_recycle"] = 60

        opciones_engine["connect_args"] = connect_args

        engine = create_engine(cadena_conexion, **opciones_engine)

        @event.listens_for(engine, "connect")
        def receive_connect(dbapi_conn, connection_record):
            if hasattr(dbapi_conn, "ping"):
                dbapi_conn.ping(False)

        return engine

    def _obtener_engine_nodo(self, nombre: str):
        if nombre not in self.engines:
            self.engines[nombre] = self._crear_engine_para_nodo(nombre)
        return self.engines[nombre]

    def _ordenar_nodos_candidatos(self):
        nodos_sanos = [n for n in self.nodos.keys() if self._puede_intentar_nodo(n)]
        if nodos_sanos:
            inicio = self.indice_rotacion % len(nodos_sanos)
            return nodos_sanos[inicio:] + nodos_sanos[:inicio]
        return list(self.nodos.keys())

    def _seleccionar_nodo_activo(self) -> str:
        nodos_candidatos = self._ordenar_nodos_candidatos()
        if not nodos_candidatos:
            return list(self.nodos.keys())[0]

        nodo = nodos_candidatos[0]
        self.indice_rotacion = (self.indice_rotacion + 1) % len(nodos_candidatos)
        return nodo

    def _puede_intentar_nodo(self, nombre: str) -> bool:
        if self.estado_nodos[nombre] == EstadoNodo.SANO:
            return True

        if nombre not in self.timestamp_fallo:
            return True

        tiempo_transcurrido = datetime.now() - self.timestamp_fallo[nombre]
        return tiempo_transcurrido >= timedelta(seconds=self.intervalo_reintento)

    def reportar_fallo(self, nombre_nodo: str):
        self.estado_nodos[nombre_nodo] = EstadoNodo.CAIDO
        self.timestamp_fallo[nombre_nodo] = datetime.now()
        logger.warning(f"Nodo {nombre_nodo} marcado como caído")
        self._registrar_evento_contenedor(
            nodo=nombre_nodo,
            evento_tipo="nodo_down",
            descripcion=f"Fallo detectado en {nombre_nodo}",
        )

    def reportar_recuperacion(self, nombre_nodo: str):
        self.estado_nodos[nombre_nodo] = EstadoNodo.SANO
        self.timestamp_fallo.pop(nombre_nodo, None)
        logger.info(f"Nodo {nombre_nodo} recuperado")
        self._registrar_evento_contenedor(
            nodo=nombre_nodo,
            evento_tipo="nodo_up",
            descripcion=f"Recuperación detectada en {nombre_nodo}",
        )

    def verificar_nodo(self, nombre_nodo: str) -> tuple[bool, str]:
        try:
            engine = self._obtener_engine_nodo(nombre_nodo)
            with engine.connect() as conexion:
                conexion.exec_driver_sql("SELECT 1")
            self.reportar_recuperacion(nombre_nodo)
            return True, "operativo"
        except SQLAlchemyError as error:
            self.reportar_fallo(nombre_nodo)
            return False, str(error)
        except Exception as error:
            self.reportar_fallo(nombre_nodo)
            return False, str(error)

    def obtener_salud_nodo(self, nombre_nodo: str) -> EstadoNodo:
        return self.estado_nodos[nombre_nodo]

    def obtener_salud_todos(self) -> Dict[str, str]:
        return {nombre: self.estado_nodos[nombre].value for nombre in self.nodos.keys()}

    def obtener_engine(self):
        # Fast path: verificar que el engine cacheado sigue vivo antes de devolverlo
        if (
            self.engine is not None
            and self.nodo_activo is not None
            and self.estado_nodos.get(self.nodo_activo) == EstadoNodo.SANO
        ):
            try:
                with self.engine.connect() as conn:
                    conn.exec_driver_sql("SELECT 1")
                return self.engine
            except Exception:
                # El nodo cayó — marcar caído sin intentar escribir en BD (evita recursión)
                nodo = self.nodo_activo
                self.estado_nodos[nodo] = EstadoNodo.CAIDO
                self.timestamp_fallo[nodo] = datetime.now()
                self.engine = None
                self.nodo_activo = None
                logger.warning(f"Nodo {nodo} caído detectado en fast path, buscando alternativa")

        # Slow path: escanear todos los nodos hasta encontrar uno sano
        ultimo_error = None
        nodo_anterior = self.nodo_activo
        for nombre in self._ordenar_nodos_candidatos():
            exito, mensaje = self.verificar_nodo(nombre)
            if exito:
                nuevo_engine = self._obtener_engine_nodo(nombre)
                if nodo_anterior and nodo_anterior != nombre:
                    self._registrar_evento_contenedor(
                        nodo=nodo_anterior,
                        evento_tipo="failover",
                        descripcion=f"Conmutado desde {nodo_anterior} hacia {nombre}",
                        nodo_fallback=nombre,
                    )
                self.engine = nuevo_engine
                self.nodo_activo = nombre
                return self.engine
            ultimo_error = RuntimeError(mensaje)

        if ultimo_error is not None:
            raise ultimo_error
        raise RuntimeError("No hay nodos MySQL disponibles")

    def invalidar_engine(self) -> None:
        """Marca el nodo activo como caído y limpia el caché para forzar re-selección."""
        if self.nodo_activo:
            self.reportar_fallo(self.nodo_activo)
        self.engine = None
        self.nodo_activo = None

    def obtener_nodo_activo(self) -> str | None:
        return self.nodo_activo

    def _registrar_evento_contenedor(
        self,
        nodo: str,
        evento_tipo: str,
        descripcion: str | None = None,
        nodo_fallback: str | None = None,
    ) -> None:
        if not self.engines and self.engine is None:
            return

        motores = []
        if self.engine is not None:
            motores.append(self.engine)
        for engine_nodo in self.engines.values():
            if engine_nodo not in motores:
                motores.append(engine_nodo)

        if not motores:
            return

        sentencia = text(
            """
            INSERT INTO eventos_contenedores (timestamp, nodo, evento_tipo, descripcion, nodo_fallback)
            VALUES (:timestamp, :nodo, :evento_tipo, :descripcion, :nodo_fallback)
            """
        )
        parametros = {
            "timestamp": datetime.utcnow(),
            "nodo": nodo,
            "evento_tipo": evento_tipo,
            "descripcion": descripcion,
            "nodo_fallback": nodo_fallback,
        }

        for engine_eventos in motores:
            try:
                with engine_eventos.begin() as conexion:
                    conexion.execute(sentencia, parametros)
                return
            except SQLAlchemyError:
                continue

        logger.warning("No se pudo persistir el evento %s para %s", evento_tipo, nodo)

    def crear_sesion(self):
        engine = self.obtener_engine()
        from sqlalchemy.orm import sessionmaker

        fabrica = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        return fabrica()
