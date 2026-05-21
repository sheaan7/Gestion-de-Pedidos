import { generarIdLocal } from '../generadorIdLocal.js'

test('genera un id estable aunque crypto.randomUUID no exista', () => {
  const cryptoOriginal = globalThis.crypto
  globalThis.crypto = undefined

  try {
    const id = generarIdLocal()
    expect(id).toMatch(/^id-\d+-/)
  } finally {
    globalThis.crypto = cryptoOriginal
  }
})
