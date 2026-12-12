// IndexedDB mínimo, sin dependencias. Guarda configuración (credencial, llaves) y la cola de eventos.
const NOMBRE = "checador";
const VERSION = 1;

let abierta: Promise<IDBDatabase> | null = null;

export function abrir(): Promise<IDBDatabase> {
  abierta ??= new Promise((ok, mal) => {
    const req = indexedDB.open(NOMBRE, VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      db.createObjectStore("config");
      db.createObjectStore("cola", { keyPath: "id" });
    };
    req.onsuccess = () => ok(req.result);
    req.onerror = () => mal(req.error);
  });
  return abierta;
}

export function _reiniciarParaPruebas() {
  abierta = null;
}

function peticion<T>(req: IDBRequest<T>): Promise<T> {
  return new Promise((ok, mal) => {
    req.onsuccess = () => ok(req.result);
    req.onerror = () => mal(req.error);
  });
}

export async function leer<T>(almacen: string, clave: IDBValidKey): Promise<T | undefined> {
  const db = await abrir();
  return peticion(db.transaction(almacen).objectStore(almacen).get(clave));
}

export async function guardar(almacen: string, valor: unknown, clave?: IDBValidKey): Promise<void> {
  const db = await abrir();
  const tx = db.transaction(almacen, "readwrite");
  tx.objectStore(almacen).put(valor, clave);
  await new Promise<void>((ok, mal) => {
    tx.oncomplete = () => ok();
    tx.onerror = () => mal(tx.error);
  });
}

export async function todos<T>(almacen: string): Promise<T[]> {
  const db = await abrir();
  return peticion(db.transaction(almacen).objectStore(almacen).getAll());
}

export async function borrar(almacen: string, clave: IDBValidKey): Promise<void> {
  const db = await abrir();
  const tx = db.transaction(almacen, "readwrite");
  tx.objectStore(almacen).delete(clave);
  await new Promise<void>((ok) => (tx.oncomplete = () => ok()));
}
