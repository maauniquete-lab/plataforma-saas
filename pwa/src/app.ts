// Pantalla de checar: PIN → ¿eres tú? → checar → confirmación (§4, §11, §13, §47–48).
import * as A from "./almacen";
import { ErrorRed, llamar } from "./api";
import * as Cola from "./cola";
import { crearLlaveDispositivo } from "./cripto";
import { uuidv7 } from "./uuidv7";

const NOMBRES: Record<string, string> = {
  ENTRADA: "Entrada",
  SALIDA_COMIDA: "Salida a comer",
  REGRESO_COMIDA: "Regreso de comer",
  SALIDA: "Salida",
  ESPECIAL: "Evento especial",
};
const SIMBOLO: Record<string, string> = { COMPLETADO: "✅", SIGUIENTE: "🟢", EN_ESPERA: "🔒", OMITIDO: "⚠️" };
const REGRESO_KIOSCO_MS = 6000;

interface Config {
  credencial: string;
  tipo: "KIOSCO" | "PERSONAL";
  nombre: string;
  llaveSincronizacion: string;
  llave: CryptoKeyPair;
}

interface PasoLinea {
  tipo: string;
  estado: string;
  hora: string | null;
}

const app = document.getElementById("app")!;
let config: Config | undefined;
let pin = "";
let regreso: number | undefined;

const hora = (iso: string | null) =>
  iso ? new Date(iso).toLocaleTimeString("es-MX", { hour: "2-digit", minute: "2-digit" }) : "";

function el<K extends keyof HTMLElementTagNameMap>(tag: K, props: Partial<HTMLElementTagNameMap[K]> = {}, ...hijos: (Node | string)[]) {
  const n = Object.assign(document.createElement(tag), props);
  n.append(...hijos);
  return n;
}

async function barraEstado() {
  const n = (await Cola.pendientes()).length;
  return el("div", { className: "estado" }, `${navigator.onLine ? "En línea" : "Sin conexión"}${n ? ` · ${n} por sincronizar` : ""}`);
}

async function pintar(...nodos: Node[]) {
  app.replaceChildren(await barraEstado(), ...nodos);
}

// ---------- Activación ----------
async function activar(codigo: string) {
  await pintar(el("h1", {}, "Autorizando este dispositivo…"));
  const { llave, jwk } = await crearLlaveDispositivo();
  try {
    const r = await llamar("activar", { activacion: codigo, llave_publica: jwk });
    if (r.status !== 200) return pantallaSinActivar("El código no es válido o ya se usó. Pide uno nuevo.");
    const credencial = r.datos.credencial as string;
    const estado = await llamar("estado", undefined, credencial);
    config = { credencial, llave, llaveSincronizacion: r.datos.llave_sincronizacion, tipo: estado.datos.instalacion.tipo, nombre: estado.datos.instalacion.nombre };
    await A.guardar("config", config, "dispositivo");
    history.replaceState(null, "", "/checar/");
    pantallaPin();
  } catch (e) {
    if (e instanceof ErrorRed) pantallaSinActivar("Se necesita internet para autorizar el dispositivo.");
    else throw e;
  }
}

function pantallaSinActivar(motivo = "") {
  pintar(
    el("h1", {}, "Este dispositivo no está autorizado"),
    el("p", {}, "Pide a tu administrador el código QR o enlace de activación."),
    ...(motivo ? [el("p", { className: "mensaje-error" }, motivo)] : []),
  );
}

// ---------- PIN ----------
function pantallaPin(mensaje = "") {
  pin = "";
  const puntos = el("div", { className: "puntos", ariaLabel: "PIN" }, ...Array.from({ length: 4 }, () => el("span")));
  const teclado = el("div", { className: "teclado" });
  const pulsar = (d: string) => {
    if (d === "⌫") pin = pin.slice(0, -1);
    else if (pin.length < 4) pin += d;
    puntos.querySelectorAll("span").forEach((s, i) => s.classList.toggle("lleno", i < pin.length));
    if (pin.length === 4) identificar();
  };
  for (const d of ["1", "2", "3", "4", "5", "6", "7", "8", "9", "", "0", "⌫"]) {
    const b = el("button", { type: "button", textContent: d, ariaLabel: d === "⌫" ? "Borrar" : d });
    if (!d) b.style.visibility = "hidden";
    // pointerdown en lugar de click: respuesta inmediata en pantallas táctiles.
    b.addEventListener("pointerdown", (ev) => {
      ev.preventDefault();
      if (d) pulsar(d);
    });
    teclado.append(b);
  }
  pintar(
    el("h1", {}, config?.tipo === "PERSONAL" ? "Tu PIN" : "Ingresa tu PIN"),
    puntos,
    ...(mensaje ? [el("p", { className: "mensaje-error", role: "alert" }, mensaje)] : []),
    teclado,
  );
}

// ---------- Identificación y evento ----------
async function identificar() {
  const intento = pin;
  try {
    const r = await llamar("identificar", { pin: intento }, config!.credencial);
    if (r.status === 429) return pantallaPin(`Demasiados intentos. Espera ${r.datos.segundos} s.`);
    if (r.status !== 200) return pantallaPin("PIN incorrecto");
    pantallaEvento(intento, r.datos.trabajador.nombre, r.datos.linea, r.datos.siguiente);
  } catch (e) {
    if (!(e instanceof ErrorRed)) throw e;
    pantallaSinConexion(intento);
  }
}

function lista(linea: PasoLinea[]) {
  return el(
    "ul",
    { className: "linea" },
    ...linea.map((p) =>
      el("li", { className: p.estado }, `${SIMBOLO[p.estado] ?? ""} ${NOMBRES[p.tipo]}`, el("span", {}, p.estado === "COMPLETADO" ? hora(p.hora) : p.hora ? `prevista ${hora(p.hora)}` : "")),
    ),
  );
}

function pantallaEvento(pinActual: string, nombre: string, linea: PasoLinea[], siguiente: string | null) {
  const tipo = siguiente ?? "ESPECIAL";
  const checar = el("button", { type: "button", className: "primario", textContent: `Registrar ${NOMBRES[tipo].toLowerCase()}` });
  checar.addEventListener("click", () => enviar(pinActual, tipo), { once: true });
  const noSoy = el("button", { type: "button", className: "secundario", textContent: "No soy yo" });
  noSoy.addEventListener("click", () => pantallaPin());
  pintar(el("h1", {}, `¿Eres ${nombre}?`), lista(linea), checar, noSoy);
}

function pantallaSinConexion(pinActual: string) {
  // Sin conexión el kiosco no puede saber quién eres ni tu siguiente evento: eliges y se valida al sincronizar.
  const botones = ["ENTRADA", "SALIDA_COMIDA", "REGRESO_COMIDA", "SALIDA"].map((t) => {
    const b = el("button", { type: "button", className: "secundario", textContent: NOMBRES[t] });
    b.addEventListener("click", () => guardarSinConexion(pinActual, t), { once: true });
    return b;
  });
  pintar(el("h1", {}, "Sin conexión"), el("p", {}, "Elige tu evento. Se confirmará al volver el internet."), ...botones);
}

async function enviar(pinActual: string, tipo: string) {
  const id = uuidv7();
  const datos: Record<string, unknown> = { id, pin: pinActual, tipo, hora_dispositivo: new Date().toISOString() };
  if (config!.tipo === "PERSONAL") Object.assign(datos, await ubicacion());
  try {
    const r = await llamar("checar", datos, config!.credencial);
    if (r.status >= 200 && r.status < 300) return confirmar(r.datos);
    if (r.status === 429) return pantallaPin(`Demasiados intentos. Espera ${r.datos.segundos} s.`);
    pantallaPin("No se pudo registrar. Intenta de nuevo.");
  } catch (e) {
    if (!(e instanceof ErrorRed)) throw e;
    await guardarSinConexion(pinActual, tipo);
  }
}

async function guardarSinConexion(pinActual: string, tipo: string) {
  const ev = await Cola.encolar({
    tipo,
    pin: pinActual,
    llavePrivada: config!.llave.privateKey,
    llaveSincronizacion: config!.llaveSincronizacion,
    prefijo: config!.credencial.split(".")[1].slice(0, 4).toUpperCase(),
  });
  confirmar({ nombre: null, evento: tipo, hora: ev.hora_dispositivo, folio: null, folio_provisional: ev.folio_provisional, sincronizacion: "PENDIENTE", advertencias: [] });
}

function ubicacion(): Promise<Record<string, number>> {
  // Ubicación puntual de este evento, nunca rastreo (§43–45). Si no hay, no se inventa.
  return new Promise((ok) => {
    if (!("geolocation" in navigator)) return ok({});
    navigator.geolocation.getCurrentPosition(
      (p) => ok({ latitud: +p.coords.latitude.toFixed(6), longitud: +p.coords.longitude.toFixed(6), precision_m: Math.round(p.coords.accuracy) }),
      () => ok({}),
      { timeout: 8000, maximumAge: 60000 },
    );
  });
}

// ---------- Confirmación ----------
function confirmar(c: { nombre: string | null; evento: string; hora: string; folio: string | null; folio_provisional?: string; sincronizacion: string; advertencias: string[] }) {
  const pendiente = c.sincronizacion !== "CONFIRMADA";
  const tarjeta = el(
    "section",
    { className: "tarjeta entrar", role: "status" },
    el("h1", {}, pendiente ? "Registrada, pendiente de confirmar" : `Listo${c.nombre ? `, ${c.nombre}` : ""}`),
    el("p", {}, `${NOMBRES[c.evento]} · ${hora(c.hora)}`),
    el("p", { className: "folio" }, pendiente ? `Folio provisional ${c.folio_provisional}` : `Folio ${c.folio}`),
    ...c.advertencias.map((a) => el("p", { className: "advertencia" }, a.replaceAll("_", " ").toLowerCase())),
  );
  const listo = el("button", { type: "button", className: "secundario", textContent: "Listo" });
  listo.addEventListener("click", () => pantallaPin());
  pintar(tarjeta, listo);
  if (config!.tipo === "KIOSCO") {
    // Vuelve solo al PIN; un toque lo adelanta sin esperar (interrupt-ui).
    window.clearTimeout(regreso);
    regreso = window.setTimeout(() => pantallaPin(), REGRESO_KIOSCO_MS);
    app.addEventListener("pointerdown", () => (window.clearTimeout(regreso), pantallaPin()), { once: true });
  }
}

// ---------- Sincronización ----------
async function sincronizarAhora() {
  if (!config || !navigator.onLine) return;
  try {
    await Cola.sincronizar(async (eventos) => {
      const r = await llamar("sincronizar", { eventos }, config!.credencial);
      if (r.status !== 200) throw new ErrorRed(`sincronizar ${r.status}`);
      return r.datos;
    });
  } catch (e) {
    if (!(e instanceof ErrorRed)) console.error(e);
  }
  const estado = app.querySelector(".estado");
  if (estado) estado.replaceWith(await barraEstado());
}

async function iniciar() {
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/checar/sw.js", { scope: "/checar/" }).catch(() => {});
  // El código viaja en el fragmento (#activar=…) para que no quede en bitácoras del servidor ni en el Referer.
  const codigo = new URLSearchParams(location.hash.slice(1)).get("activar") ?? new URLSearchParams(location.search).get("activar");
  if (codigo) history.replaceState(null, "", location.pathname);
  config = await A.leer<Config>("config", "dispositivo");
  // La sincronización se arma siempre, también en la sesión que acaba de activar el dispositivo: antes solo se
  // armaba al abrir con una configuración guardada, y un kiosco recién activado no subía su cola hasta recargar.
  window.addEventListener("online", sincronizarAhora);
  window.setInterval(sincronizarAhora, 30_000);
  if (codigo) return activar(codigo);
  if (!config) return pantallaSinActivar();
  pantallaPin();
  sincronizarAhora();
}

iniciar();
