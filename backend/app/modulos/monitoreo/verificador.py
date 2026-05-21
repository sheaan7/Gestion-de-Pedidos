from concurrent.futures import ThreadPoolExecutor, as_completed
from os import getenv
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.base_datos import gestor_conexion

from .modelos import EstadoNodo


def verificar_http(ruta: str, timeout: int = 2) -> tuple[bool, str]:
    solicitud = Request(ruta, method="GET")
    try:
        with urlopen(solicitud, timeout=timeout) as respuesta:
            if 200 <= respuesta.status < 400:
                return True, "operativo"
            return False, f"HTTP {respuesta.status}"
    except HTTPError as error:
        return False, f"HTTP {error.code}"
    except URLError as error:
        razon = getattr(error, "reason", None)
        return False, str(razon or error)
    except TimeoutError:
        return False, "timeout"
    except Exception as error:
        return False, str(error)


def verificar_mysql(nombre: str) -> tuple[bool, str]:
    nombre_nodo = nombre.replace("mysql-", "", 1) if nombre.startswith("mysql-") else nombre
    try:
        exito, detalle = gestor_conexion.verificar_nodo(nombre_nodo)
        return exito, detalle
    except Exception as error:
        return False, str(error)


def _verificar_servicio(nombre: str, servicio, nodo_actual: str) -> tuple[str, bool, str]:
    if servicio.tipo == "api" and servicio.nombre == nodo_actual:
        return nombre, True, "operativo"
    if servicio.tipo == "base_datos":
        exito, detalle = verificar_mysql(servicio.nombre)
    else:
        exito, detalle = verificar_http(servicio.ruta)
    return nombre, exito, detalle


def obtener_estado_real_nodos() -> dict[str, object]:
    estado = EstadoNodo()
    nodo_actual = getenv("NOMBRE_NODO", "").strip()

    # Verificar todos los servicios en paralelo para no bloquearse en timeouts en serie
    with ThreadPoolExecutor(max_workers=len(estado.servicios)) as executor:
        futuros = {
            executor.submit(_verificar_servicio, nombre, servicio, nodo_actual): nombre
            for nombre, servicio in estado.servicios.items()
        }
        for futuro in as_completed(futuros):
            nombre, exito, detalle = futuro.result()
            if exito:
                estado.servicios[nombre].recuperar()
            else:
                estado.servicios[nombre].marcar_falla(detalle)

    return estado.como_diccionario()
