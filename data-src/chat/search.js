// Finds the site sections that best match a question (BM25 word scoring, no outside service).
import { SECTIONS } from "./knowledge.js";

const STOP = new Set("a an and are as at be been but by can could do does for from had has have how i if in into is it its just me my of on or our please so tell than that the their them then there they this to us was we were what when where which who will with would you your about get got need want lambton capital".split(" "));
const SAME = {
  cost: "fee", costs: "fee", charge: "fee", charges: "fee", price: "fee", pricing: "fee", smsf: "super", superannuation: "super",
  ato: "tax", bas: "tax", factory: "workshop", deposit: "lvr", borrow: "lvr", licence: "licensed", license: "licensed", accredited: "licensed",
  expire: "expiry", expires: "expiry", expiring: "expiry", expired: "expiry", refinancing: "refinance", refinanced: "refinance",
  daycare: "childcare", dentist: "dental", doctor: "medical", documents: "ask", paperwork: "ask", complain: "complaint", referral: "refer", referrals: "refer", referring: "refer",
};
const words = (t) => (t.toLowerCase().replace(/['’]/g, "").match(/[a-z]+|\d+/g) || []).filter((w) => !STOP.has(w) && w.length > 1)
  .map((w) => SAME[w] || w).map((w) => (w.length > 4 && w.endsWith("s") && !w.endsWith("ss") ? w.slice(0, -1) : w)).map((w) => SAME[w] || w);

const DOCS = SECTIONS.map((s) => {
  const tf = new Map(); let len = 0;
  for (const [t, weight] of [[s.page, 2], [s.head, 3], [s.text, 1]]) for (const w of words(t)) { tf.set(w, (tf.get(w) || 0) + weight); len += weight; }
  return { s, tf, len };
});
const AVG = DOCS.reduce((n, d) => n + d.len, 0) / DOCS.length;
const DF = new Map();
for (const d of DOCS) for (const w of d.tf.keys()) DF.set(w, (DF.get(w) || 0) + 1);

export function search(asked, limit = 7) {
  const q = new Map();
  asked.slice(-3).reverse().forEach((t, i) => { for (const w of new Set(words(t))) q.set(w, Math.max(q.get(w) || 0, [1, 0.4, 0.2][i])); });
  const scored = DOCS.map((d) => {
    let score = 0;
    for (const [w, weight] of q) {
      const f = d.tf.get(w); if (!f) continue;
      const idf = Math.log(1 + (DOCS.length - DF.get(w) + 0.5) / (DF.get(w) + 0.5));
      score += weight * idf * (f * 2.2) / (f + 1.2 * (0.25 + 0.75 * d.len / AVG));
    }
    return { s: d.s, score };
  }).filter((x) => x.score > 0).sort((a, b) => b.score - a.score);
  const out = [], perPage = {};
  for (const { s } of scored) {
    if ((perPage[s.path] = (perPage[s.path] || 0) + 1) > 4) continue;
    out.push(s); if (out.length === limit) break;
  }
  return out;
}
export const asText = (list) => list.length ? list.map((s) => `[${s.path}] ${s.page}: ${s.head}\n${s.text.trim()}`).join("\n\n") : "No matching section was found.";
