// One short-lived process per batch. Only Node's built-in crypto handles key material.
import { createECDH, createCipheriv, createPrivateKey, hkdfSync, randomBytes, sign } from "node:crypto";
import { readFileSync } from "node:fs";

const b64 = bytes => bytes.toString("base64url");
const decode = value => Buffer.from(value, "base64url");
const request = JSON.parse(readFileSync(0, "utf8"));

function generate() {
  const pair = createECDH("prime256v1");
  const point = pair.generateKeys();
  const key = { kty: "EC", crv: "P-256", x: b64(point.subarray(1, 33)), y: b64(point.subarray(33)),
    d: b64(Buffer.from(pair.getPrivateKey().toString("hex").padStart(64, "0"), "hex")) };
  return { publicKey: b64(point), key };
}

// RFC 8291 §3.4 and RFC 8188: a single final record, fresh salt and sender key per message.
function encrypt(keys, message) {
  const client = decode(keys.p256dh);
  const pair = createECDH("prime256v1");
  const sender = pair.generateKeys();
  const info = Buffer.concat([Buffer.from("WebPush: info\0"), client, sender]);
  const ikm = hkdfSync("sha256", pair.computeSecret(client), decode(keys.auth), info, 32);
  const salt = randomBytes(16);
  const derive = (label, size) => hkdfSync("sha256", ikm, salt, "Content-Encoding: " + label + "\0", size);
  const cipher = createCipheriv("aes-128-gcm", derive("aes128gcm", 16), derive("nonce", 12));
  const body = Buffer.concat([salt, Buffer.from([0, 0, 16, 0, 65]), sender,
    cipher.update(JSON.stringify(message) + "\x02"), cipher.final(), cipher.getAuthTag()]);
  if (body.length > 4096) throw Error("Oversized notification");
  return body;
}

function authorization(endpoint, identity, subject) {
  const jwt = value => b64(Buffer.from(JSON.stringify(value)));
  const claims = { aud: new URL(endpoint).origin, exp: Math.floor(Date.now()/1000) + 3600, sub: subject };
  const unsigned = jwt({ typ: "JWT", alg: "ES256" }) + "." + jwt(claims);
  const key = createPrivateKey({ key: identity.key, format: "jwk" });
  const signature = sign("sha256", Buffer.from(unsigned), { key, dsaEncoding: "ieee-p1363" });
  return "vapid t=" + unsigned + "." + b64(signature) + ", k=" + identity.publicKey;
}

async function send({ subscription, message }) {
  try {
    const { endpoint, keys } = subscription;
    const options = { method: "POST", redirect: "error", signal: AbortSignal.timeout(12000),
      headers: { Authorization: authorization(endpoint, request.identity, request.subject),
        TTL: "1800", Urgency: "high", "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream" },
      body: encrypt(keys, message) };
    for (let attempt = 0; ; attempt++) {
      const response = await fetch(endpoint, options);
      await response.body?.cancel();
      if (attempt || response.status < 500 || response.headers.has("retry-after")) return response.status;
      await new Promise(resolve => setTimeout(resolve, 1000));
    }
  } catch { return 0; }
}
console.log(JSON.stringify(request.generate ? generate() : await Promise.all(request.jobs.map(send))));
