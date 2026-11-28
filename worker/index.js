// Visual Death Art: erzeugt Bilder mit Workers AI (FLUX.2 klein). Nur mit Bearer-Token (Secret BILD_TOKEN).
// POST /v1/bild  {prompt, breite, hoehe, modell, seed?, vorlagen?: [base64-PNG]}  →  {bild: base64}
const MODELLE = { schnell: "@cf/black-forest-labs/flux-2-klein-4b", fein: "@cf/black-forest-labs/flux-2-klein-9b" };

function gleich(a, b) {
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json" } });
const mass = (w, s) => Math.min(1920, Math.max(256, Math.round((Number(w) || s) / 16) * 16));

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname !== "/v1/bild" || request.method !== "POST") return json({ fehler: "nicht gefunden" }, 404);
    const token = (request.headers.get("authorization") || "").replace(/^Bearer\s+/i, "");
    if (!env.BILD_TOKEN || !gleich(token, env.BILD_TOKEN)) return json({ fehler: "nicht berechtigt" }, 401);
    let d;
    try { d = await request.json(); } catch { return json({ fehler: "kein JSON" }, 400); }
    const modell = MODELLE[d.modell || "schnell"];
    const prompt = String(d.prompt || "").trim().slice(0, 4000);
    if (!modell || !prompt) return json({ fehler: "Modell oder Bildbefehl fehlt" }, 400);
    const form = new FormData();
    form.append("prompt", prompt);
    form.append("width", String(mass(d.breite, 1280)));
    form.append("height", String(mass(d.hoehe, 720)));
    if (Number.isInteger(d.seed)) form.append("seed", String(d.seed));
    try {
      (Array.isArray(d.vorlagen) ? d.vorlagen.slice(0, 4) : []).forEach((b64, i) => {
        const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
        form.append(`input_image_${i}`, new Blob([bytes], { type: "image/png" }), `vorlage${i}.png`);
      });
      const verpackt = new Response(form);
      const r = await env.AI.run(modell, { multipart: { body: verpackt.body, contentType: verpackt.headers.get("content-type") } });
      return json({ bild: r.image });
    } catch (e) {
      return json({ fehler: String(e.message || e).slice(0, 300) }, 502);
    }
  },
};
