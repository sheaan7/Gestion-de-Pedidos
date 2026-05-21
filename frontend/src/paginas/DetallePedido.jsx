import { useContext, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ContextoAuth } from '../contextos/ContextoAuth'
import { actualizarEstadoPedido, eliminarPedido, obtenerPedido } from '../servicios/api'
import { generarIdLocal } from '../utilidades/generadorIdLocal'

const opcionesEstado = ['pendiente', 'en_proceso', 'enviado', 'entregado']

export default function DetallePedido() {
  const { id } = useParams()
  const { token, usuario } = useContext(ContextoAuth)
  const [pedido, setPedido] = useState(null)
  const [estadoSeleccionado, setEstadoSeleccionado] = useState('')
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [exito, setExito] = useState('')
  const navegar = useNavigate()
  const esAdmin = usuario?.rol === 'admin'

  const cargarPedido = async () => {
    try {
      const datos = await obtenerPedido(id, token)
      setPedido({
        ...datos,
        detalles: (datos.detalles || []).map((detalle) => ({
          ...detalle,
          id: detalle.id ?? generarIdLocal()
        }))
      })
      setEstadoSeleccionado(datos.estado)
    } catch (err) {
      setError(err.message || 'No se pudo cargar el pedido')
    } finally {
      setCargando(false)
    }
  }

  useEffect(() => {
    if (token) {
      cargarPedido()
      return
    }

    if (!token) {
      setError('Debes iniciar sesión para ver este pedido')
      setCargando(false)
    }
  }, [token, id])

  const manejarActualizarEstado = async (evento) => {
    evento.preventDefault()
    setError('')
    setExito('')
    try {
      const actualizado = await actualizarEstadoPedido(id, estadoSeleccionado, token)
      setPedido(actualizado)
      setExito('Estado actualizado correctamente')
    } catch (err) {
      setError(err.message || 'No se pudo actualizar el estado')
    }
  }

  const manejarEliminar = async () => {
    try {
      await eliminarPedido(id, token)
      navegar('/pedidos')
    } catch (err) {
      setError(err.message || 'No se pudo eliminar el pedido')
    }
  }

  if (cargando) {
    return <div className="cargando">Cargando pedido...</div>
  }

  if (!pedido) {
    return (
      <section className="seccion">
        <h1 className="titulo-seccion">Pedido no encontrado</h1>
        {error && <div className="mensaje-error">{error}</div>}
        <Link className="boton boton-secundario" to="/pedidos">Volver a pedidos</Link>
      </section>
    )
  }

  const detallesPedido = pedido.detalles || []
  const totalPedido = Number(pedido.total ?? 0).toFixed(2)
  const estadoPedido = pedido.estado || 'pendiente'

  return (
    <section className="seccion">
      <div className="fila" style={{ alignItems: 'center', justifyContent: 'space-between' }}>
        <div>
          <h1 className="titulo-seccion">Pedido #{pedido.id}</h1>
          <p>Creado: {new Date(pedido.creado_en).toLocaleString('es-ES')}</p>
        </div>
        {esAdmin && (
          <div className="acciones">
            <Link className="boton boton-secundario" to={`/pedidos/${pedido.id}/editar`}>
              Editar
            </Link>
            <button type="button" className="boton boton-peligro" onClick={manejarEliminar}>
              Eliminar
            </button>
          </div>
        )}
      </div>
      {error && <div className="mensaje-error">{error}</div>}
      {exito && <div className="mensaje-exito">{exito}</div>}
      <div className="tarjeta">
        <div className="fila">
          <div>
            <h3>Estado</h3>
            <span className={`estado-etiqueta estado-${estadoPedido}`}>{estadoPedido}</span>
          </div>
          <div>
            <h3>Dirección</h3>
            <p>{pedido.direccion_entrega}</p>
          </div>
          <div>
            <h3>Total</h3>
            <p>${totalPedido}</p>
          </div>
        </div>
      </div>
      {esAdmin && (
        <form className="formulario" onSubmit={manejarActualizarEstado}>
          <h3>Actualizar estado</h3>
          <div className="fila">
            <label className="campo">
              Nuevo estado
              <select
                value={estadoSeleccionado}
                onChange={(evento) => setEstadoSeleccionado(evento.target.value)}
              >
                {opcionesEstado.map((opcion) => (
                  <option key={opcion} value={opcion}>
                    {opcion.replace('_', ' ')}
                  </option>
                ))}
              </select>
            </label>
            <button type="submit" className="boton boton-primario">
              Guardar estado
            </button>
          </div>
        </form>
      )}
      <div className="tarjeta">
        <h3>Detalles</h3>
        <div className="detalle-lista">
          {detallesPedido.map((detalle) => (
            <div className="detalle-item" key={detalle.id}>
              <div>
                <strong>{detalle.nombre_producto}</strong>
                <div>
                  {detalle.cantidad} x ${Number(detalle.precio_unitario ?? 0).toFixed(2)}
                </div>
              </div>
              <div>${Number(detalle.subtotal ?? 0).toFixed(2)}</div>
            </div>
          ))}
        </div>
      </div>
      <div className="resumen-total">Total: ${totalPedido}</div>
    </section>
  )
}
