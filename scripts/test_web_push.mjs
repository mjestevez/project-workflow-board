// Exercise the complete sender without contacting a push service.
import { strict as assert } from "node:assert";
import { createECDH, randomBytes, createPublicKey, verify, webcrypto } from "node:crypto";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const sender = fileURLToPath(new URL("../plugins/feature-board/skills/feature-board/scripts/web-push.mjs", import.meta.url));
if (process.argv[1] === sender) {
  global.fetch = async (endpoint, { headers, body }) => {
    console.error(JSON.stringify({ headers, bytes: body.toString("base64") }));
    return { status: 201 };
  };
} else {
  const identity = JSON.parse(spawnSync(process.execPath, [sender], { input: '{"generate":true}' }).stdout);
  const client = createECDH("prime256v1");
  const point = client.generateKeys(), auth = randomBytes(16);
  const subscription = { endpoint: "https://web.push.apple.com/test",
    keys: { p256dh: point.toString("base64url"), auth: auth.toString("base64url") } };
  const message = { title: "Revisión de la tarea", reason: "Aprobación pendiente" };
  const input = JSON.stringify({ identity, subject: "https://board.test", jobs: [{subscription, message}] });
  const result = spawnSync(process.execPath, ["--import", import.meta.url, sender], { input });
  assert.deepEqual(JSON.parse(result.stdout), [201]);
  const { headers, bytes } = JSON.parse(result.stderr);
  const [, token, key] = headers.Authorization.match(/^vapid t=(.+), k=(.+)$/);
  assert.equal(key, identity.publicKey);
  const [head, claims, signature] = token.split(".");
  const payload = JSON.parse(Buffer.from(claims, "base64url"));
  assert.equal(payload.aud, "https://web.push.apple.com");
  assert.equal(payload.sub, "https://board.test");
  const publicKey = createPublicKey({ format: "jwk", key: identity.key });
  assert(verify("sha256", Buffer.from(head+"."+claims), { key: publicKey, dsaEncoding: "ieee-p1363" },
    Buffer.from(signature, "base64url")));
  const record = Buffer.from(bytes, "base64");
  assert.equal(record.readUInt32BE(16), 4096);
  assert.equal(record[20], 65);
  const senderKey = record.subarray(21,86), salt = record.subarray(0,16);
  const { subtle } = webcrypto;
  async function expand(secret, salt, info, bits) {
    const key = await subtle.importKey("raw", secret, "HKDF", false, ["deriveBits"]);
    return subtle.deriveBits({ name: "HKDF", hash: "SHA-256", info, salt }, key, bits);
  }
  const ikm = await expand(client.computeSecret(senderKey), auth,
    Buffer.concat([Buffer.from("WebPush: info\x00"), point, senderKey]), 256);
  const cek = await expand(ikm, salt, Buffer.from("Content-Encoding: aes128gcm\x00"), 128);
  const iv = await expand(ikm, salt, Buffer.from("Content-Encoding: nonce\x00"), 96);
  const aes = await subtle.importKey("raw", cek, "AES-GCM", false, ["decrypt"]);
  const clear = await subtle.decrypt({ name: "AES-GCM", iv }, aes, record.subarray(86));
  assert.equal(Buffer.from(clear).toString(), JSON.stringify(message)+"\x02");
}
