import "fake-indexeddb/auto";
import { beforeEach, describe, expect, it } from "vitest";
import * as A from "../src/almacen";
import * as Cola from "../src/cola";
import { crearLlaveDispositivo, mensajeFirmado } from "../src/cripto";
import { uuidv7 } from "../src/uuidv7";

async function pemPrueba() {
  const par = await crypto.subtle.generateKey(
    { name: "RSA-OAEP", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" },
    true,
    ["encrypt", "decrypt"],
  );
  const spki = new Uint8Array(await crypto.subtle.exportKey("spki", par.publicKey));
  return `-----BEGIN PUBLIC KEY-----\n${btoa(String.fromCharCode(...spki))}\n-----END PUBLIC KEY-----`;
}

let pem: string;
let llave: CryptoKeyPair;

beforeEach(async () => {
  indexedDB = new IDBFactory();
  A._reiniciarParaPruebas();
  pem ??= await pemPrueba();
  llave ??= (await crearLlaveDispositivo()).llave;
});

const encolar = (tipo = "ENTRADA", ahora?: Date) =>
  Cola.encolar({ tipo, pin: "4826", llavePrivada: llave.privateKey, llaveSincronizacion: pem, prefijo: "K1", ahora });

describe("uuidv7", () => {
  it("tiene versión 7, variante RFC y ordena por tiempo", () => {
    const a = uuidv7(1_700_000_000_000);
    const b = uuidv7(1_700_000_000_001);
    expect(a).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    expect(a < b).toBe(true);
  });
});

describe("mensaje firmado", () => {
  it("coincide con el formato de checador/sobres.py", () => {
    const m = mensajeFirmado({ id: "x", tipo: "ENTRADA", hora_dispositivo: "h", contador_local: 3, folio_provisional: "" });
    expect(new TextDecoder().decode(m)).toBe("x|ENTRADA|h|3|");
  });
});

describe("cola sin conexión", () => {
  it("guarda el evento firmado, con PIN cifrado y folio provisional; el PIN no queda legible", async () => {
    const ev = await encolar();
    expect(ev.folio_provisional).toBe("P-K1-1");
    expect(ev.contador_local).toBe(1);
    expect(ev.firma.length).toBeGreaterThan(80);
    expect(JSON.stringify(await A.todos("cola"))).not.toContain("4826");
    expect((await encolar()).contador_local).toBe(2);
  });

  it("un error de red deja todo pendiente", async () => {
    await encolar();
    await expect(Cola.sincronizar(async () => { throw new Error("red"); })).rejects.toThrow();
    expect(await Cola.pendientes()).toHaveLength(1);
  });

  it("solo confirma lo que el servidor acusó y no reenvía lo confirmado", async () => {
    const a = await encolar("ENTRADA");
    const b = await encolar("SALIDA");
    let enviados: string[] = [];
    const n = await Cola.sincronizar(async (eventos) => {
      enviados = (eventos as { id: string }[]).map((e) => e.id);
      return { resultados: [{ id: a.id, respuesta: "ACEPTADO", folio: "C-00000001" }] };
    });
    expect(n).toBe(1);
    expect(enviados).toEqual([a.id, b.id]);
    expect((await Cola.pendientes()).map((e) => e.id)).toEqual([b.id]);
  });

  it("no envía campos internos de la cola", async () => {
    await encolar();
    let enviado: Record<string, unknown> = {};
    await Cola.sincronizar(async (eventos) => ((enviado = (eventos as Record<string, unknown>[])[0]), { resultados: [] }));
    expect(Object.keys(enviado).sort()).toEqual(["contador_local", "firma", "folio_provisional", "hora_dispositivo", "id", "pin_cifrado", "tipo"]);
  });

  it("borra confirmados después de 30 días, nunca antes", async () => {
    const ev = await encolar();
    const t0 = Date.now();
    await Cola.sincronizar(async () => ({ resultados: [{ id: ev.id, respuesta: "YA_EXISTIA", folio: "C-1" }] }), t0);
    await Cola.sincronizar(async () => ({ resultados: [] }), t0);
    expect(await A.todos("cola")).toHaveLength(1);
    await encolar();
    await Cola.sincronizar(async () => ({ resultados: [] }), t0 + 31 * 24 * 3600 * 1000);
    expect((await A.todos<{ id: string }>("cola")).map((e) => e.id)).not.toContain(ev.id);
  });
});
