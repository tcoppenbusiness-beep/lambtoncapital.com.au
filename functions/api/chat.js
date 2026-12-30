// Website chat assistant. POST /api/chat  { messages: [{ role, content }] }
// Live since 30 Dec 2026. To switch it off on the live site, set LIVE_ON_PRODUCTION
// to false here and in public/js/chat.js.
// Runs an open model on Cloudflare Workers AI (binding "AI" in wrangler.jsonc).
// Free plan: 10,000 neurons a day, then requests fail until 00:00 UTC.
import { PATHS } from "../../data-src/chat/knowledge.js";
import { PROMPT, CORE, REMINDER } from "../../data-src/chat/prompt.js";
import { search, asText } from "../../data-src/chat/search.js";

const LIVE_ON_PRODUCTION = true;
const MODEL = "@cf/openai/gpt-oss-120b"; // Gemma 4 26B tried 30 Dec 2026: 32 seconds and no answer
const MAX_USER_TURNS = 15;
const MAX_USER_CHARS = 800;
const MAX_REPLY_CHARS = 3000;
const PER_IP_10_MIN = 20;

const FALLBACK = "I can't answer that one here, because it depends on your deal and on each lender's rules. Thomas can look at it properly if you leave your details.";
// Statements about approval that must never reach a visitor, even if the model slips.
const BLOCKED = /\b(you(?:'d| would|'ll| will)? (?:definitely |probably |likely |certainly )?(?:qualify|be approved|get approved)|you(?:'re| are) (?:likely to be |already )?(?:pre-?)?approved|we guarantee|guaranteed approval|(?:the )?(?:best|lowest|cheapest) rates?|we(?:'re| are) (?:an? )?(?:independent|impartial|unbiased))\b/i;
const NEGATED = /\b(can't|cannot|can not|don't|do not|won't|not|never|no|whether|if)\b[^.?!]{0,60}$/i;

const json = (status, body) => new Response(JSON.stringify(body), {
  status, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex" },
});

function hostAllowed(host) {
  if (host === "localhost" || host === "127.0.0.1") return true;
  if (host.endsWith(".lambtoncapital-com-au.pages.dev")) return true;
  return LIVE_ON_PRODUCTION && host === "lambtoncapital.com.au";
}

// Strips emails and long numbers (phone, TFN, card, account) before anything leaves for the AI provider.
export function redact(s) {
  return s.replace(/[^\s@]+@[^\s@]+\.[^\s@]+/g, "[email removed]")
    .replace(/(?<![\d$,.])\+?\d(?:[ -]?\d){7,}(?!\d|,\d)/g, (m) => {
      const digits = m.replace(/\D/g, "");
      return /^\d+0{5}$/.test(m) ? m : digits.length >= 8 ? "[number removed]" : m; // leaves 10000000
    });
}

export function clean(text) {
  let contact = /\[\[CONTACT\]\]|leave your (?:contact )?(?:details|info)/i.test(text);
  let t = text.replace(/\[\[CONTACT\]\]/g, "").replace(/[\u202f\u00a0\u2009]/g, " ").replace(/[\u2010\u2011]/g, "-").replace(/(\d%?)\s*[–-]\s*(?=\d)/g, "$1 to ").replace(/\s+[—–]\s+|—/g, ", ").replace(/(\d) %/g, "$1%").replace(/\*\*/g, "").trim();
  t = t.replace(/\[([^\]]+)\]\(([^)]*)\)/g, (m, label, href) => {
    const path = href.replace(/^https:\/\/lambtoncapital\.com\.au/, "") || "/";
    return PATHS.includes(path.split("#")[0]) ? `[${label}](${path})` : label;
  });
  const hit = BLOCKED.exec(t);
  if (hit && !NEGATED.test(t.slice(0, hit.index))) return { reply: FALLBACK, contact: true, blocked: true };
  if (!t) return { reply: FALLBACK, contact: true };
  return { reply: t, contact };
}

// Every % and $ figure in a reply must come from the site text, the visitor, or our published fee maths.
export function strayFigure(reply, source) {
  const nums = (t, re) => [...t.matchAll(re)].map((m) => parseFloat(m[1].replace(/,/g, "")) * (({ k: 1e3, m: 1e6, million: 1e6 })[(m[2] || "").toLowerCase()] || 1));
  const PCT = /(\d+(?:\.\d+)?)\s?(?:%|per cent|(?=\s?(?:–|-|to)\s?\d+(?:\.\d+)?\s?%))/g;
  const USD = /\$\s?([\d,]+(?:\.\d+)?)\s?(k|m|million)?\b/gi;
  const okPct = new Set(nums(source, PCT));
  for (const n of [...okPct]) okPct.add(100 - n); // deposit is the rest of the LVR
  const amounts = nums(source, USD), okUsd = new Set(amounts);
  for (const n of amounts) for (const r of [0.0125, 0.0175]) okUsd.add(Math.round(n * r));
  const badPct = nums(reply, PCT).find((n) => !okPct.has(n));
  if (badPct !== undefined) return badPct + "%";
  const badUsd = nums(reply, USD).find((n) => !okUsd.has(Math.round(n)));
  return badUsd === undefined ? null : "$" + badUsd;
}

// Per-instance only, so it slows abuse rather than stopping it. The free daily allowance is the hard cap.
const hits = new Map();
function tooMany(ip) {
  const now = Date.now();
  if (hits.size > 5000) hits.clear();
  const recent = (hits.get(ip) || []).filter((t) => now - t < 600000);
  recent.push(now); hits.set(ip, recent);
  return recent.length > PER_IP_10_MIN;
}

export function validate(body) {
  const list = body && body.messages;
  if (!Array.isArray(list) || !list.length || list.length > MAX_USER_TURNS * 2) return null;
  const out = [];
  for (let i = 0; i < list.length; i++) {
    const m = list[i], role = i % 2 ? "assistant" : "user";
    if (!m || m.role !== role || typeof m.content !== "string" || !m.content.trim()) return null;
    if (m.content.length > (role === "user" ? MAX_USER_CHARS : MAX_REPLY_CHARS)) return null;
    out.push({ role, content: role === "user" ? redact(m.content.trim()) : m.content });
  }
  return out.length % 2 ? out : null; // must end on a visitor message
}

export async function onRequest({ request, env }) {
  const url = new URL(request.url);
  if (!hostAllowed(url.hostname)) return json(404, { error: "not_found" });
  if (request.method !== "POST") return json(405, { error: "method" });
  if (request.headers.get("Origin") !== url.origin) return json(403, { error: "origin" });
  if (tooMany(request.headers.get("CF-Connecting-IP") || "local")) return json(429, { error: "busy" });

  const raw = await request.text();
  if (raw.length > 60000) return json(413, { error: "too_long" });
  let messages = null;
  try { messages = validate(JSON.parse(raw)); } catch { /* handled below */ }
  if (!messages) return json(400, { error: "bad_request" });
  if (!env.AI) return json(503, { error: "not_configured" });

  const asked = messages.filter((m) => m.role === "user").map((m) => m.content);
  const context = CORE + "\n\nSITE SECTIONS\n" + asText(search(asked));
  try {
    const data = await env.AI.run(MODEL, {
      messages: [{ role: "system", content: PROMPT + "\n\n" + context + "\n\n" + REMINDER }, ...messages.slice(-7)],
      max_tokens: 1200, max_completion_tokens: 1200, temperature: 0.2, reasoning_effort: "low",
    });
    const choice = data?.choices?.[0]?.message?.content ?? data?.response ?? "";
    const text = typeof choice === "string" ? choice : "";
    if (!text) { console.log("chat empty reply"); return json(200, { reply: FALLBACK, contact: true }); }
    let { reply, contact, blocked } = clean(text);
    // Open the form only when they describe their own situation, ask for a person, or we couldn't answer.
    const personal = /\b(i'm|i’m|i've|i’ve|i want|i need|i have|my|our|we're|we've|we want|we need|call|contact|speak|someone|refer)\b/i.test(asked[asked.length - 1]);
    const unanswered = /\b(can't|can’t|cannot|don't have|don’t have|isn't something|not able)\b/i.test(reply);
    if (!blocked && !personal && !unanswered) contact = false;
    const stray = strayFigure(reply, context + "\n" + messages.map((m) => m.content).join("\n"));
    if (stray) { reply = FALLBACK; contact = true; }
    if (blocked || stray) console.log("chat reply replaced:", blocked ? "wording" : "figure " + stray);
    return json(200, { reply, contact });
  } catch (e) {
    const limit = /neuron|3036|4006|daily|quota/i.test(String(e.message));
    console.log("chat error", e.name, String(e.message).slice(0, 200));
    return limit ? json(429, { error: "daily_limit" }) : json(502, { error: "upstream" });
  }
}
