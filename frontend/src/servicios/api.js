class CircuitBreaker {
  constructor(umbralFallos = 3, tiempoReintento = 30000) {
    this.estado = 'CERRADO'
    this.contadorFallos = 0
    this.umbralFallos = umbralFallos
    this.tiempoReintento = tiempoReintento
    this.timestampApertura = null
  }

  registrarFallo() {
    this.contadorFallos++
    if (this.contadorFallos >= this.umbralFallos) {
      // Solo actualizar el timestamp al ABRIR por primera vez o al volver de SEMI_ABIERTO.
      // Si ya estaba ABIERTO, NO resetear el timer: eso evita que los reintentos
      // del polling reinicien el reloj y el circuit nunca se recupere.
      if (this.estado !== 'ABIERTO') {
        this.timestampApertura = Date.now()
      }
      this.estado = 'ABIERTO'
    }
  }

  registrarExito() {
    this.contadorFallos = 0
    this.estado = 'CERRADO'
  }

  puedeIntentarAhora() {
    if (this.estado === 'CERRADO') {
      return true
    }
    if (this.estado === 'ABIERTO') {
      const tiempoTranscurrido = Date.now() - this.timestampApertura
      if (tiempoTranscurrido >= this.tiempoReintento) {
        this.estado = 'SEMI_ABIERTO'
        return true
      }
      return false
    }
    return this.estado === 'SEMI_ABIERTO'
  }

  obtenerEstado() {
    return this.estado
  }
}

class RetryManager {
  constructor(maxReintentos = Infinity) {
    this.intentos = 0
    this.maxReintentos = maxReintentos
  }

  calcularDelay(numeroIntento) {
    if (numeroIntento >= 5) {
      return 60000
    }
    const delayMs = Math.pow(2, numeroIntento) * 1000
    return Math.min(delayMs, 60000)
  }

  registrarIntento() {
    this.intentos++
  }

  registrarExito() {
    this.intentos = 0
  }

  obtenerIntentos() {
    return this.intentos
  }

  hayIntentosPendientes() {
    return this.intentos < this.maxReintentos
  }
}

// umbralFallos=5: el dashboard lanza 4 requests paralelos, no abrir con solo 3
// tiempoReintento=5000: nginx hace el failover en <1s, no tiene sentido bloquear 30s
const circuitBreaker = new CircuitBreaker(5, 5000)
const retryManager = new RetryManager()

const URL_BASE = (typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_URL) || ''
const TIEMPO_ESPERA_MS = 5000
const RETRY_INICIAL_MS = 100
const RETRY_MAXIMO_MS = 2000

const esMetodoSeguro = (metodo = 'GET') => ['GET', 'HEAD', 'OPTIONS'].includes(metodo.toUpperCase())

const esErrorTransitorio = (error) => {
  if (error?.estado >= 500) {
    return true
  }
  return error instanceof TypeError || error?.name === 'AbortError'
}

const construirUrl = (ruta) => `${URL_BASE}${ruta}`
const esperar = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

const leerRespuesta = async (respuesta) => {
  if (respuesta.status === 204) {
    return null
  }
  const tipo = respuesta.headers.get('content-type') || ''
  if (tipo.includes('application/json')) {
    return await respuesta.json()
  }
  const texto = await respuesta.text()
  return texto ? { mensaje: texto } : null
}

const normalizarEncabezados = (encabezados = {}, token) => {
  const resultado = {
    'Content-Type': 'application/json',
    ...encabezados
  }
  if (token) {
    resultado.Authorization = `Bearer ${token}`
  }
  return resultado
}

async function solicitudUnaVez(ruta, opciones = {}, token, { timeoutMs = TIEMPO_ESPERA_MS } = {}) {
  const controlador = typeof AbortController !== 'undefined' ? new AbortController() : null
  const idTiempo = controlador ? setTimeout(() => controlador.abort(), timeoutMs) : null
  try {
    const respuesta = await fetch(construirUrl(ruta), {
      ...opciones,
      signal: controlador?.signal,
      headers: normalizarEncabezados(opciones.headers, token)
    })
    const datos = await leerRespuesta(respuesta)
    if (!respuesta.ok) {
      const mensaje = datos?.detail || datos?.mensaje || 'Error en la solicitud'
      const error = new Error(mensaje)
      error.estado = respuesta.status
      throw error
    }
    return datos
  } catch (error) {
    if (error?.name === 'AbortError') {
      const timeoutError = new Error('La solicitud tardó demasiado en responder')
      timeoutError.estado = 504
      throw timeoutError
    }
    throw error
  } finally {
    if (idTiempo) {
      clearTimeout(idTiempo)
    }
  }
}

async function solicitudConReintento(ruta, opciones = {}, token, config = {}) {
  const metodo = (opciones.method || 'GET').toUpperCase()
  if (!esMetodoSeguro(metodo)) {
    return solicitudUnaVez(ruta, opciones, token, config)
  }

  // Default 5 reintentos para evitar loops infinitos cuando el backend está completamente caído
  const maxIntentos = Number.isFinite(config.maxIntentos) ? config.maxIntentos : 5
  let intento = 0
  let ultimoError
  while (true) {
    if (intento >= maxIntentos) {
      throw ultimoError || new Error('Se alcanzó el límite de reintentos')
    }
    try {
      return await solicitudUnaVez(ruta, opciones, token, config)
    } catch (error) {
      ultimoError = error
      if (!esErrorTransitorio(error)) {
        throw error
      }
      const delay = Math.min(RETRY_INICIAL_MS * Math.pow(2, intento), RETRY_MAXIMO_MS)
      intento += 1
      await esperar(delay)
    }
  }
}

const solicitud = async (ruta, opciones = {}, token) => solicitudUnaVez(ruta, opciones, token)

export const registrarUsuario = (datos) =>
  solicitud('/api/autenticacion/registro', {
    method: 'POST',
    body: JSON.stringify(datos)
  })

export const iniciarSesion = (credenciales) =>
  solicitud('/api/autenticacion/login', {
    method: 'POST',
    body: JSON.stringify(credenciales)
  })

export const obtenerUsuarioActual = (token) =>
  solicitudConReintento('/api/autenticacion/me', {}, token)

export const listarPedidos = (token) => solicitudConReintento('/api/pedidos', {}, token)

export const obtenerPedido = (id, token) => solicitudConReintento(`/api/pedidos/${id}`, {}, token)

export const crearPedido = (datos, token) =>
  solicitud('/api/pedidos', {
    method: 'POST',
    body: JSON.stringify(datos)
  }, token)

export const actualizarPedido = (id, datos, token) =>
  solicitud(`/api/pedidos/${id}`, {
    method: 'PUT',
    body: JSON.stringify(datos)
  }, token)

export const eliminarPedido = (id, token) =>
  solicitud(`/api/pedidos/${id}`, {
    method: 'DELETE'
  }, token)

export const actualizarEstadoPedido = (id, estado, token) =>
  solicitud(`/api/pedidos/${id}/estado`, {
    method: 'PATCH',
    body: JSON.stringify({ estado })
  }, token)

export const obtenerSalud = (config = {}) => solicitudConReintento('/api/salud', {}, undefined, config)

export const obtenerSaludDetalle = (config = {}) => solicitudConReintento('/api/salud/detalle', {}, undefined, config)

export const obtenerMonitoreoEstado = (token, config = {}) =>
  solicitudConReintento('/api/monitoreo/estado', {}, token, config)

export const obtenerSaludNodos = (token, config = {}) =>
  solicitudConReintento('/api/monitoreo/nodos/salud', {}, token, config)

export const simularFalla = ({ servicio, detalle } = {}, token) =>
  solicitud('/api/monitoreo/falla', {
    method: 'POST',
    body: JSON.stringify({
      servicio: servicio || 'backend-nodo-1',
      detalle: detalle || null
    })
  }, token)

export const recuperarMonitoreo = ({ servicio } = {}, token) =>
  solicitud('/api/monitoreo/recuperar', {
    method: 'POST',
    body: JSON.stringify({
      servicio: servicio || null
    })
  }, token)

export { CircuitBreaker, RetryManager, solicitudUnaVez, solicitudConReintento, realizarLlamadaConReintentos }

function realizarLlamadaConReintentos(url, opciones = {}, token, config = {}) {
  const ruta = url.startsWith(URL_BASE) ? url.slice(URL_BASE.length) : url
  return solicitudConReintento(ruta, opciones, token, config)
}
