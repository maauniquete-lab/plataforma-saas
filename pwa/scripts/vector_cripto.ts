// Genera un evento firmado y un sobre de PIN con el mismo código que usa la PWA, para que las pruebas de Python
// comprueben que ambos lados hablan el mismo formato. Uso: node --experimental-strip-types scripts/vector_cripto.ts <pem>
import { cifrarPin, crearLlaveDispositivo, firmar } from "../src/cripto.ts";

const pem = process.argv[2];
const { llave, jwk } = await crearLlaveDispositivo();
const evento = {
  id: "0193f000-0000-7000-8000-00000000abcd",
  tipo: "ENTRADA",
  hora_dispositivo: "2026-12-12T14:00:00.000Z",
  contador_local: 7,
  folio_provisional: "P-ABCD-7",
};
const salida = { jwk, evento: { ...evento, firma: await firmar(llave.privateKey, evento), pin_cifrado: await cifrarPin(pem, "4826", evento.id) } };
process.stdout.write(JSON.stringify(salida));
