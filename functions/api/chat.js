// Website chat assistant. POST /api/chat  { messages: [{ role, content }] }
// STAGING ONLY: preview deployments answer, production returns 404 until
// LIVE_ON_PRODUCTION is true here and in public/js/chat.js.
// Needs the secret ANTHROPIC_API_KEY (Cloudflare Pages > Settings > Variables and Secrets > Preview).
import { KNOWLEDGE, PATHS } from "../../data-src/chat/knowledge.js";
import { PROMPT } from "../../data-src/chat/prompt.js";

const LIVE_ON_PRODUCTION = false;
const MODEL = "claude-sonnet-5-6";
const MAX_USER_TURNS = 15;
const MAX_USER_CHARS = 800;
const MAX_REPLY_CHARS = 3000;
const PER_IP_10_MIN = 20;

const SYSTEM = [{
  type: "text",
  text: PROMPT + "\n\nSITE PAGES\n" + KNOWLEDGE,
  cache_control: { type: "ephemeral" },
}];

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
  let contact = /\[\[CONTACT\]\]/.test(text);
  let t = text.replace(/\[\[CONTACT\]\]/g, "").replace(/\s*—\s*/g, ", ").replace(/\*\*/g, "").trim();
  t = t.replace(/\[([^\]]+)\]\(([^)]*)\)/g, (m, label, href) => {
    const path = href.replace(/^https:\/\/lambtoncapital\.com\.au/, "") || "/";
    return PATHS.includes(path.split("#")[0]) ? `[${label}](${path})` : label;
  });
  const hit = BLOCKED.exec(t);
  if (hit && !NEGATED.test(t.slice(0, hit.index))) return { reply: FALLBACK, contact: true, blocked: true };
  if (!t) return { reply: FALLBACK, contact: true };
  return { reply: t, contact };
}

// Per-instance only, so it slows abuse rather than stopping it. The prepaid credit on the API account is the hard cap.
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
  if (!env.ANTHROPIC_API_KEY) return json(503, { error: "not_configured" });

  try {
    const res = await fetch((env.ANTHROPIC_BASE_URL || "https://api.anthropic.com") + "/v1/messages", {
      method: "POST",
      headers: { "content-type": "application/json", "x-api-key": env.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01" },
      body: JSON.stringify({
        model: MODEL, max_tokens: 2000, output_config: { effort: "low" }, system: SYSTEM, messages,
      }),
      signal: AbortSignal.timeout(45000),
    });
    if (!res.ok) {
      // Status and error type only: message text is never logged.
      const err = await res.json().catch(() => ({}));
      console.log("chat upstream", res.status, err?.error?.type);
      return json(502, { error: "upstream" });
    }
    const data = await res.json();
    const text = (data.content || []).filter((b) => b.type === "text").map((b) => b.text).join("");
    if (data.stop_reason === "refusal" || !text) return json(200, { reply: FALLBACK, contact: true });
    const { reply, contact, blocked } = clean(text);
    if (blocked) console.log("chat reply blocked by wording check");
    return json(200, { reply, contact });
  } catch (e) {
    console.log("chat error", e.name);
    return json(502, { error: "upstream" });
  }
}
