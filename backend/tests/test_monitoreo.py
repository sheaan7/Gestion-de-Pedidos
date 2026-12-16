def test_falla_y_recuperacion(cliente, encabezados_admin, monkeypatch):
    from app.modulos.monitoreo import verificador

    # /estado verifica los nodos por red; en pruebas no existen
    monkeypatch.setattr(verificador, "verificar_http", lambda ruta, timeout=2: (True, "operativo"))
    monkeypatch.setattr(verificador, "verificar_mysql", lambda nombre: (True, "operativo"))

    respuesta_estado = cliente.get("/api/monitoreo/estado")
    assert respuesta_estado.status_code == 200
    assert respuesta_estado.json()["estado"] == "ok"
    assert "servicios" in respuesta_estado.json()
    assert len(respuesta_estado.json()["servicios"]) >= 3

    respuesta_falla = cliente.post(
        "/api/monitoreo/falla",
        headers=encabezados_admin,
        json={"servicio": "backend-nodo-1", "detalle": "nodo caido"},
    )
    assert respuesta_falla.status_code == 200
    assert respuesta_falla.json()["estado"] == "falla"
    assert respuesta_falla.json()["servicio_afectado"] == "backend-nodo-1"
    assert respuesta_falla.json()["incidencia_actual"]["detalle"] == "nodo caido"
    assert respuesta_falla.json()["resumen"]["caidos"] == 1

    respuesta_salud = cliente.get("/api/salud")
    assert respuesta_salud.status_code == 503
    assert respuesta_salud.json()["estado"] == "falla"

    respuesta_recuperar = cliente.post(
        "/api/monitoreo/recuperar",
        headers=encabezados_admin,
        json={"servicio": "backend-nodo-1"},
    )
    assert respuesta_recuperar.status_code == 200
    assert respuesta_recuperar.json()["estado"] == "ok"
    assert respuesta_recuperar.json()["resumen"]["caidos"] == 0


def test_salud_nodos_refleja_verificacion_real(cliente, monkeypatch):
    from app.modulos.monitoreo import verificador
    from app.configuracion import obtener_configuracion

    configuracion = obtener_configuracion()

    def verificar_http(ruta: str, timeout: int = 2):
      if "backend-nodo-1" in ruta:
          return False, "backend-nodo-1 no responde"
      return True, "operativo"

    def verificar_mysql(nombre: str):
      return True, "operativo"

    monkeypatch.setattr(verificador, "verificar_http", verificar_http)
    monkeypatch.setattr(verificador, "verificar_mysql", verificar_mysql)
    monkeypatch.setenv("NOMBRE_NODO", "backend-nodo-2")

    respuesta_login = cliente.post(
        "/api/autenticacion/login",
        json={
            "correo": configuracion.admin_correo,
            "clave": configuracion.admin_clave,
        },
    )
    assert respuesta_login.status_code == 200
    token = respuesta_login.json()["token_acceso"]

    respuesta = cliente.get(
        "/api/monitoreo/nodos/salud",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["resumen"]["caidos"] == 1
    assert any(
        servicio["nombre"] == "backend-nodo-1" and servicio["estado"] == "falla"
        for servicio in datos["servicios"]
    )


def test_verificar_mysql_usa_resultado_real(monkeypatch):
    from app.modulos.monitoreo import verificador

    monkeypatch.setattr(
        verificador.gestor_conexion,
        "verificar_nodo",
        lambda nombre: (False, f"{nombre} sin conexión"),
    )

    exito, detalle = verificador.verificar_mysql("mysql-nodo-1")
    assert exito is False
    assert detalle == "nodo-1 sin conexión"


def test_falla_y_recuperar_exigen_admin(cliente):
    assert cliente.post("/api/monitoreo/falla", json={"servicio": "backend-nodo-1"}).status_code == 401
    assert cliente.post("/api/monitoreo/recuperar").status_code == 401
