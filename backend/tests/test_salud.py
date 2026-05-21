def test_salud_ok(cliente):
    respuesta = cliente.get("/api/salud")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["estado"] == "ok"


def test_salud_detalle(cliente):
    respuesta = cliente.get("/api/salud/detalle")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["estado"] == "ok"


def test_salud_incluye_headers_de_trazabilidad(cliente):
    respuesta = cliente.get("/api/salud")
    assert respuesta.status_code == 200
    assert respuesta.headers["X-Backend-Node"]
    assert "X-DB-Node" in respuesta.headers
    assert respuesta.headers["X-Response-Time-Ms"].isdigit()
    assert respuesta.headers["X-Request-ID"]


def test_salud_respeta_request_id_entrante(cliente):
    respuesta = cliente.get("/api/salud", headers={"X-Request-ID": "req-prueba-123"})
    assert respuesta.status_code == 200
    assert respuesta.headers["X-Request-ID"] == "req-prueba-123"
