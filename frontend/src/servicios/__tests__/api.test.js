import { jest } from '@jest/globals'
import { CircuitBreaker, RetryManager, obtenerSalud, solicitudUnaVez } from '../api.js';

describe('CircuitBreaker', () => {
  test('debe estar en estado CERRADO inicialmente', () => {
    const breaker = new CircuitBreaker(3, 5000);
    expect(breaker.obtenerEstado()).toBe('CERRADO');
  });

  test('debe cambiar a ABIERTO después de 3 fallos', () => {
    const breaker = new CircuitBreaker(3, 5000);
    breaker.registrarFallo();
    breaker.registrarFallo();
    breaker.registrarFallo();
    expect(breaker.obtenerEstado()).toBe('ABIERTO');
  });

  test('debe permitir intento en estado CERRADO', () => {
    const breaker = new CircuitBreaker(3, 5000);
    expect(breaker.puedeIntentarAhora()).toBe(true);
  });

  test('no debe permitir intento en estado ABIERTO', () => {
    const breaker = new CircuitBreaker(1, 5000);
    breaker.registrarFallo();
    expect(breaker.puedeIntentarAhora()).toBe(false);
  });

  test('debe resetear en CERRADO después de éxito', () => {
    const breaker = new CircuitBreaker(3, 5000);
    breaker.registrarFallo();
    breaker.registrarExito();
    expect(breaker.obtenerEstado()).toBe('CERRADO');
  });
});

describe('RetryManager', () => {
  test('debe calcular backoff exponencial correcto', () => {
    const manager = new RetryManager();
    expect(manager.calcularDelay(0)).toBe(1000);
    expect(manager.calcularDelay(1)).toBe(2000);
    expect(manager.calcularDelay(2)).toBe(4000);
    expect(manager.calcularDelay(3)).toBe(8000);
    expect(manager.calcularDelay(4)).toBe(16000);
    expect(manager.calcularDelay(5)).toBe(60000);
  });

  test('debe resetearse después de éxito', () => {
    const manager = new RetryManager();
    manager.registrarIntento();
    manager.registrarIntento();
    manager.registrarExito();
    expect(manager.obtenerIntentos()).toBe(0);
  });
});

describe('solicitudes HTTP', () => {
  afterEach(() => {
    jest.restoreAllMocks();
    jest.useRealTimers();
  });

  test('solicitudUnaVez corta una petición colgada con timeout', async () => {
    jest.useFakeTimers();
    global.fetch = jest.fn((_, opciones = {}) => new Promise((_, reject) => {
      opciones.signal?.addEventListener('abort', () => {
        const error = new Error('Aborted')
        error.name = 'AbortError'
        reject(error)
      }, { once: true })
    }))

    const promesa = solicitudUnaVez('/api/salud', {}, null, { timeoutMs: 50 })
    const expectativa = expect(promesa).rejects.toThrow('La solicitud tardó demasiado en responder')

    await jest.advanceTimersByTimeAsync(50);

    await expectativa
  });

  test('obtenerSalud reintenta una vez ante un fallo transitorio', async () => {
    global.fetch = jest
      .fn()
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        headers: new Headers({ 'content-type': 'application/json' }),
        json: async () => ({ estado: 'ok' })
      });

    const resultado = await obtenerSalud();

    expect(resultado).toEqual({ estado: 'ok' });
    expect(global.fetch).toHaveBeenCalledTimes(2);
  });

  test('obtenerSalud sigue reintentando ante 503 hasta obtener éxito', async () => {
    jest.useFakeTimers();
    global.fetch = jest
      .fn()
      .mockResolvedValueOnce({
        ok: false,
        status: 503,
        headers: new Headers({ 'content-type': 'application/json' }),
        json: async () => ({ detail: 'Servicio no disponible' })
      })
      .mockResolvedValueOnce({
        ok: false,
        status: 503,
        headers: new Headers({ 'content-type': 'application/json' }),
        json: async () => ({ detail: 'Servicio no disponible' })
      })
      .mockResolvedValueOnce({
        ok: false,
        status: 503,
        headers: new Headers({ 'content-type': 'application/json' }),
        json: async () => ({ detail: 'Servicio no disponible' })
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        headers: new Headers({ 'content-type': 'application/json' }),
        json: async () => ({ estado: 'ok' })
      });

    const promesa = obtenerSalud();
    await jest.advanceTimersByTimeAsync(1000);
    const resultado = await promesa;

    expect(resultado).toEqual({ estado: 'ok' });
    expect(global.fetch).toHaveBeenCalledTimes(4);
  });
});
