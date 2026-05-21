from app.base_datos import construir_nodos_mysql


def test_construir_nodos_mysql_convierte_cadenas_en_nodos():
    cadenas = (
        "mysql+pymysql://usuario:clave@mysql-nodo-1:3306/pedidos",
        "mysql+pymysql://usuario:clave@mysql-nodo-2:3306/pedidos",
    )

    assert construir_nodos_mysql(cadenas) == {
        "nodo-1": cadenas[0],
        "nodo-2": cadenas[1],
    }
