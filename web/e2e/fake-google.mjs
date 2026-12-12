/**
 * A stand-in for Google in the browser tests. It speaks the same protocol and signs real
 * tokens, so the app runs its normal code. Only started by playwright.config.ts.
 */
import { createHash, createPrivateKey, createPublicKey, generateKeyPairSync, randomUUID, sign } from "node:crypto";
import { createServer } from "node:http";

const BASE = "http://127.0.0.1:8022";
const { privateKey } = generateKeyPairSync("rsa", { modulusLength: 2048, privateKeyEncoding: { type: "pkcs8", format: "pem" }, publicKeyEncoding: { type: "spki", format: "pem" } });
const jwk = { ...createPublicKey(createPrivateKey(privateKey)).export({ format: "jwk" }), kid: "e2e", alg: "RS256", use: "sig" };
const PEOPLE = {
  priya: { sub: "e2e-priya", email: "priya@larkfield.example", name: "Priya Nair", hd: "larkfield.example" },
  stranger: { sub: "e2e-stranger", email: "stranger@gmail.com", name: "A Stranger" },
};
const codes = new Map();
const encode = (value) => Buffer.from(JSON.stringify(value)).toString("base64url");
const escape = (text) => text.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);

createServer(async (req, res) => {
  const url = new URL(req.url, BASE);
  const json = (status, body) => res.writeHead(status, { "Content-Type": "application/json" }).end(JSON.stringify(body));
  if (url.pathname === "/.well-known/openid-configuration")
    return json(200, { issuer: BASE, authorization_endpoint: `${BASE}/auth`, token_endpoint: `${BASE}/token`, jwks_uri: `${BASE}/keys` });
  if (url.pathname === "/keys") return json(200, { keys: [jwk] });
  if (url.pathname === "/auth") {
    const back = (params) => `${url.searchParams.get("redirect_uri")}?${new URLSearchParams({ state: url.searchParams.get("state"), ...params })}`;
    const links = Object.entries(PEOPLE).map(([id, person]) => {
      const code = randomUUID();
      codes.set(code, { person: PEOPLE[id], nonce: url.searchParams.get("nonce"), challenge: url.searchParams.get("code_challenge") });
      return `<p><a href="${escape(back({ code }))}">${person.name}</a></p>`;
    });
    return res
      .writeHead(200, { "Content-Type": "text/html" })
      .end(`<!doctype html><title>Fake Google</title><h1>Choose an account</h1>${links.join("")}<a href="${escape(back({ error: "access_denied" }))}">Cancel</a>`);
  }
  if (url.pathname === "/token") {
    let body = "";
    for await (const part of req) body += part;
    const form = new URLSearchParams(body);
    const grant = codes.get(form.get("code"));
    codes.delete(form.get("code"));
    const proof = createHash("sha256").update(form.get("code_verifier") ?? "").digest("base64url");
    if (!grant || proof !== grant.challenge || form.get("client_secret") !== "e2e-secret") return json(400, { error: "invalid_grant" });
    const now = Math.floor(Date.now() / 1000);
    const claims = { iss: BASE, aud: form.get("client_id"), iat: now, exp: now + 600, nonce: grant.nonce, email_verified: true, ...grant.person };
    const unsigned = `${encode({ alg: "RS256", kid: "e2e", typ: "JWT" })}.${encode(claims)}`;
    return json(200, { id_token: `${unsigned}.${sign("sha256", Buffer.from(unsigned), privateKey).toString("base64url")}` });
  }
  json(404, {});
}).listen(8022, "127.0.0.1");
