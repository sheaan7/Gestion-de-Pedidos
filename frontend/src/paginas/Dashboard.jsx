import { useEffect, useState } from 'react'
import { obtenerSaludNodos } from '../servicios/api'
import TarjetaEstado from '../componentes/TarjetaEstado'

export default function Dashboard() {
  const [saludNodos, setSaludNodos] = useState(null)
  const [cargando, setCargando] = useState(true)

  useEffect(() => {
    let activo = true
    let intervalo = null
    let peticionEnCurso = false

    const ciclo = async () => {
      if (!activo || peticionEnCurso) return
      peticionEnCurso = true
      try {
        const datos = await obtenerSaludNodos(undefined, { maxIntentos: 3, timeoutMs: 2000 })
        if (activo) {
          setSaludNodos(datos)
          setCargando(false)
        }
      } catch {
        if (activo) setCargando(false)
      } finally {
        peticionEnCurso = false
        if (activo) intervalo = setTimeout(ciclo, 3000)
      }
    }

    ciclo()
    return () => {
      activo = false
      if (intervalo) clearTimeout(intervalo)
    }
  }, [])

  const resumen = saludNodos?.resumen
  const servicios = saludNodos?.servicios || []
  const hayFalla = resumen?.caidos > 0

  if (cargando) {
    return (
      <section className="seccion">
        <div className="cabecera-seccion">
          <h1 className="titulo-seccion">Dashboard de monitoreo</h1>
        </div>
        <div className="cargando">Verificando estado de los nodos...</div>
      </section>
    )
  }

  return (
    <section className="seccion">
      <div className="cabecera-seccion">
        <h1 className="titulo-seccion">Dashboard de monitoreo</h1>
        <p>Estado en tiempo real de todos los nodos del sistema.</p>
      </div>

      <div className="tarjetas-grid">
        <TarjetaEstado
          titulo="Salud general"
          valor={saludNodos?.estado || '...'}
          descripcion={saludNodos?.detalle || 'Cargando...'}
          estado={saludNodos?.estado === 'ok' ? 'ok' : 'falla'}
        />
        <TarjetaEstado
          titulo="Servicios operativos"
          valor={resumen ? `${resumen.operativos}/${resumen.total}` : '...'}
          descripcion="Nodos respondiendo correctamente."
          estado={hayFalla ? 'falla' : 'ok'}
        />
        <TarjetaEstado
          titulo="Nodos caídos"
          valor={resumen ? String(resumen.caidos) : '...'}
          descripcion={hayFalla ? saludNodos.detalle : 'Sin incidencias detectadas'}
          estado={hayFalla ? 'falla' : 'ok'}
        />
        <TarjetaEstado
          titulo="Última verificación"
          valor={saludNodos ? 'Reciente' : '...'}
          descripcion={saludNodos?.actualizado_en || 'Sin datos aún'}
          estado="ok"
        />
      </div>

      <div className="tarjeta">
        <h3>Mapa de servicios</h3>
        <div className="tabla-monitoreo">
          {servicios.length === 0 ? (
            <p>Cargando estado de los nodos...</p>
          ) : (
            servicios.map((servicio) => (
              <article key={servicio.nombre} className="fila-servicio">
                <div>
                  <strong>{servicio.nombre}</strong>
                  <p>{servicio.tipo}</p>
                </div>
                <span className={`estado-etiqueta estado-${servicio.estado}`}>
                  {servicio.estado}
                </span>
                <div className="texto-mono">{servicio.ruta}</div>
                <div className="texto-mono">{servicio.detalle}</div>
                <div className="texto-mono">{servicio.ultimo_evento}</div>
              </article>
            ))
          )}
        </div>
      </div>
    </section>
  )
}
