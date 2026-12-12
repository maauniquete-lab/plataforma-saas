// Llave del dispositivo (ECDSA P-256, privada no exportable) y sobre del PIN (RSA-OAEP) — ADR-0003.
export interface EventoFirmable {
  id: string;
  tipo: string;
  hora_dispositivo: string;
  contador_local: number;
  folio_provisional: string;
}

export function b64url(bytes: ArrayBuffer | Uint8Array): string {
  const arr = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  let s = "";
  for (const x of arr) s += String.fromCharCode(x);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

// Debe coincidir con checador/sobres.py: mensaje_firmado (valores vacíos o 0 se escriben como "").
export function mensajeFirmado(e: EventoFirmable): Uint8Array {
  const campos = [e.id, e.tipo, e.hora_dispositivo, e.contador_local, e.folio_provisional];
  return new TextEncoder().encode(campos.map((v) => (v ? String(v) : "")).join("|"));
}

export async function crearLlaveDispositivo(): Promise<{ llave: CryptoKeyPair; jwk: JsonWebKey }> {
  const llave = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, false, ["sign", "verify"]);
  const jwk = await crypto.subtle.exportKey("jwk", llave.publicKey);
  return { llave, jwk: { kty: jwk.kty, crv: jwk.crv, x: jwk.x, y: jwk.y } };
}

export async function firmar(privada: CryptoKey, e: EventoFirmable): Promise<string> {
  const firma = await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, privada, mensajeFirmado(e) as BufferSource);
  return b64url(firma);
}

function pemABytes(pem: string): Uint8Array {
  const b64 = pem.replace(/-----[^-]+-----/g, "").replace(/\s+/g, "");
  return Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
}

export async function cifrarPin(pemPublica: string, pin: string, eventoId: string): Promise<string> {
  const llave = await crypto.subtle.importKey("spki", pemABytes(pemPublica) as BufferSource, { name: "RSA-OAEP", hash: "SHA-256" }, false, ["encrypt"]);
  const datos = new TextEncoder().encode(JSON.stringify({ pin, id: eventoId }));
  return b64url(await crypto.subtle.encrypt({ name: "RSA-OAEP" }, llave, datos as BufferSource));
}
