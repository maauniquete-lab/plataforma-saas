export class ErrorRed extends Error {}

export interface Respuesta<T = any> {
  status: number;
  datos: T;
}

export async function llamar<T = any>(ruta: string, cuerpo?: unknown, credencial?: string): Promise<Respuesta<T>> {
  let r: Response;
  try {
    r = await fetch(`/api/checador/${ruta}/`, {
      method: cuerpo === undefined ? "GET" : "POST",
      headers: {
        "Content-Type": "application/json",
        ...(credencial ? { Authorization: `Instalacion ${credencial}` } : {}),
      },
      body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
      cache: "no-store",
    });
  } catch {
    throw new ErrorRed("sin conexión");
  }
  if (r.status >= 500) throw new ErrorRed(`servidor ${r.status}`);
  return { status: r.status, datos: (await r.json().catch(() => ({}))) as T };
}
