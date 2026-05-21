import { createContext, useContext, useEffect, useMemo, useRef, useState } from 'react'
import {
  iniciarSesion as iniciarSesionApi,
  obtenerUsuarioActual,
  obtenerSalud
} from '../servicios/api'

const CLAVE_TOKEN = 'token_acceso'

export const ContextoAuth = createContext(null)

export function ProveedorAuth({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(CLAVE_TOKEN))
  const [usuario, setUsuario] = useState(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState(null)
  const [estadoConexion, establecerEstadoConexion] = useState('conectado')
  const [intentosReconexion, establecerIntentosReconexion] = useState(0)
  const referenciaUltimaConexion = useRef(Date.now())

  const limpiarSesion = () => {
    localStorage.removeItem(CLAVE_TOKEN)
    setToken(null)
    setUsuario(null)
  }

  const cargarUsuario = async (tokenActual) => {
    try {
      const usuarioActual = await obtenerUsuarioActual(tokenActual)
      setUsuario(usuarioActual)
      setToken(tokenActual)
    } catch (err) {
      // Solo cerrar sesión si el servidor rechaza explícitamente el token (401)
      // Los errores de red/504 durante failover no deben desloguear al usuario
      if (err?.estado === 401) {
        limpiarSesion()
      }
    } finally {
      setCargando(false)
    }
  }

  useEffect(() => {
    const tokenGuardado = localStorage.getItem(CLAVE_TOKEN)
    if (!tokenGuardado) {
      setCargando(false)
      return
    }
    cargarUsuario(tokenGuardado)
  }, [])

  useEffect(() => {
    let activo = true
    let temporizador = null
    let peticionEnCurso = false

    const sondearConexion = async () => {
      if (!activo || peticionEnCurso) {
        return
      }
      const tokenActivo = localStorage.getItem('token_acceso')
      if (!tokenActivo) {
        if (activo) {
          temporizador = setTimeout(sondearConexion, 5000)
        }
        return
      }
      peticionEnCurso = true
      try {
        // Usar el endpoint público de salud: no requiere autenticación ni rol admin
        await obtenerSalud({ maxIntentos: 3, timeoutMs: 800 })
        establecerEstadoConexion('conectado')
        establecerIntentosReconexion(0)
        referenciaUltimaConexion.current = Date.now()
      } catch (error) {
        const tiempoSinConexion = Date.now() - referenciaUltimaConexion.current
        if (tiempoSinConexion > 30000) {
          establecerEstadoConexion('caído')
        } else {
          establecerEstadoConexion('reconectando')
        }
        establecerIntentosReconexion((prev) => prev + 1)
      } finally {
        peticionEnCurso = false
        if (activo) {
          temporizador = setTimeout(sondearConexion, 5000)
        }
      }
    }

    sondearConexion()
    return () => {
      activo = false
      if (temporizador) {
        clearTimeout(temporizador)
      }
    }
  }, [])

  const iniciarSesion = async (credenciales) => {
    setError(null)
    const datos = await iniciarSesionApi(credenciales)
    const tokenNuevo = datos.token_acceso
    localStorage.setItem(CLAVE_TOKEN, tokenNuevo)
    setToken(tokenNuevo)
    const usuarioActual = await obtenerUsuarioActual(tokenNuevo)
    setUsuario(usuarioActual)
    return usuarioActual
  }

  const cerrarSesion = () => {
    limpiarSesion()
  }

  const valor = useMemo(
    () => ({ token, usuario, cargando, error, iniciarSesion, cerrarSesion, setError, estadoConexion, establecerEstadoConexion, intentosReconexion }),
    [token, usuario, cargando, error, estadoConexion, intentosReconexion]
  )

  return <ContextoAuth.Provider value={valor}>{children}</ContextoAuth.Provider>
}

export const usarAuth = () => useContext(ContextoAuth)
