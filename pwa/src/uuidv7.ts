// UUIDv7: ordenable por tiempo; sirve como llave de idempotencia de cada checada (§28).
export function uuidv7(ahora = Date.now(), aleatorio = crypto.getRandomValues(new Uint8Array(10))): string {
  const b = new Uint8Array(16);
  let t = ahora;
  for (let i = 5; i >= 0; i--) {
    b[i] = t % 256;
    t = Math.floor(t / 256);
  }
  b.set(aleatorio, 6);
  b[6] = (b[6] & 0x0f) | 0x70;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}
