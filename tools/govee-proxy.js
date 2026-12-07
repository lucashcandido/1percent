// Cloudflare Worker: Weiterleitung für die Govee-API, nur nötig, falls Govee Anfragen aus dem Browser blockiert.
// Einrichten: dash.cloudflare.com → Workers & Pages → Create → „Hello World“-Worker → diesen Code einfügen → Deploy.
// Die Worker-Adresse (…workers.dev) dann in Cortana unter Lampe → Weiterleitung eintragen.
// Der Govee-Schlüssel wird nicht gespeichert, sondern nur von Cortana mitgeschickt und weitergereicht.
const ALLOW_ORIGIN = "https://lucashcandido.github.io";
const cors = { "Access-Control-Allow-Origin": ALLOW_ORIGIN, "Access-Control-Allow-Headers": "Govee-API-Key, Content-Type", "Access-Control-Allow-Methods": "GET, POST, OPTIONS", "Access-Control-Max-Age": "86400" };
export default {
  async fetch(req) {
    if (req.method === "OPTIONS") return new Response(null, { headers: cors });
    const u = new URL(req.url);
    if (!u.pathname.startsWith("/router/api/v1/") || req.headers.get("Origin") !== ALLOW_ORIGIN)
      return new Response("Not found", { status: 404, headers: cors });
    const r = await fetch("https://openapi.api.govee.com" + u.pathname + u.search, {
      method: req.method,
      headers: { "Content-Type": "application/json", "Govee-API-Key": req.headers.get("Govee-API-Key") || "" },
      body: req.method === "GET" ? undefined : await req.text(),
    });
    return new Response(r.body, { status: r.status, headers: { ...cors, "Content-Type": "application/json" } });
  },
};
