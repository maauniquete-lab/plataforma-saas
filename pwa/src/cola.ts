// Cola de eventos sin conexión (§52–54). Un evento solo se marca confirmado con el acuse del servidor y se
// conserva 30 días después de confirmado.
import * as A from "./almacen";
import { type EventoFirmable, cifrarPin, firmar } from "./cripto";
import { uuidv7 } from "./uuidv7";

export interface EventoEnCola extends EventoFirmable {
  pin_cifrado: string;
  firma: string;
  estado: "PENDIENTE" | "CONFIRMADO" | "RECHAZADO";
  folio?: string;
  respuesta?: string;
  confirmado_en?: number;
}

const RETENCION_MS = 30 * 24 * 3600 * 1000;

export async function siguienteContador(): Promise<number> {
  const actual = ((await A.leer<number>("config", "contador")) ?? 0) + 1;
  await A.guardar("config", actual, "contador");
  return actual;
}

export async function encolar(opts: {
  tipo: string;
  pin: string;
  llavePrivada: CryptoKey;
  llaveSincronizacion: string;
  prefijo: string;
  ahora?: Date;
}): Promise<EventoEnCola> {
  const ahora = opts.ahora ?? new Date();
  const contador = await siguienteContador();
  const base: EventoFirmable = {
    id: uuidv7(ahora.getTime()),
    tipo: opts.tipo,
    hora_dispositivo: ahora.toISOString(),
    contador_local: contador,
    folio_provisional: `P-${opts.prefijo}-${contador}`,
  };
  const evento: EventoEnCola = {
    ...base,
    pin_cifrado: await cifrarPin(opts.llaveSincronizacion, opts.pin, base.id),
    firma: await firmar(opts.llavePrivada, base),
    estado: "PENDIENTE",
  };
  await A.guardar("cola", evento);
  return evento;
}

export async function pendientes(): Promise<EventoEnCola[]> {
  return (await A.todos<EventoEnCola>("cola")).filter((e) => e.estado === "PENDIENTE");
}

type Enviar = (eventos: unknown[]) => Promise<{ resultados: { id: string; respuesta: string; folio?: string }[] }>;

export async function sincronizar(enviar: Enviar, ahora = Date.now()): Promise<number> {
  const lista = await pendientes();
  if (!lista.length) return 0;
  const salida = lista.map(({ estado: _e, folio: _f, respuesta: _r, confirmado_en: _c, ...evento }) => evento);
  const { resultados } = await enviar(salida); // un error de red deja todo pendiente
  let confirmados = 0;
  for (const r of resultados) {
    const ev = lista.find((e) => e.id === r.id);
    if (!ev) continue;
    if (["ACEPTADO", "YA_EXISTIA", "PIN_NO_VALIDO"].includes(r.respuesta)) {
      Object.assign(ev, { estado: "CONFIRMADO", folio: r.folio, respuesta: r.respuesta, confirmado_en: ahora });
      confirmados++;
    } else if (r.respuesta === "RECHAZADO") {
      Object.assign(ev, { estado: "RECHAZADO", respuesta: r.respuesta });
    } else continue; // CONFLICTO u otro: se reintenta
    await A.guardar("cola", ev);
  }
  for (const e of await A.todos<EventoEnCola>("cola")) {
    if (e.estado === "CONFIRMADO" && e.confirmado_en && ahora - e.confirmado_en > RETENCION_MS) await A.borrar("cola", e.id);
  }
  return confirmados;
}
