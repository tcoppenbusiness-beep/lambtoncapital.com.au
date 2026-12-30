#!/usr/bin/env python3
"""Builds data-src/chat/knowledge.js, the only site content the chatbot can use.

Run after changing any page listed below:  python3 data-src/chat/build_knowledge.py
"""
import html, json, re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "public"
CORE = ["facts", "fees", "how-it-works", "contact", "about", "referral-partners", "complaints"]
PRODUCTS = [
    "commercial-property-finance", "commercial-refinance", "refinance-facility-expiry",
    "commercial-bridging-loans", "development-finance", "construction-finance",
    "development-land-finance", "residual-stock-loans", "smsf-commercial-property-loans",
    "low-doc-commercial-loans", "business-finance", "business-loan-refinance",
    "commercial-debt-restructure", "loans-to-pay-ato-debt", "business-acquisition-finance",
    "asset-equipment-finance", "equipment-leasing-chattel-mortgage", "working-capital-finance",
    "business-overdraft-line-of-credit", "invoice-finance", "trade-finance", "office-finance",
    "warehouse-finance", "factory-workshop-finance", "medical-suite-finance",
    "retail-shop-finance", "mixed-use-property-finance", "childcare-centre-finance",
    "truck-machinery-finance", "franchise-business-finance",
]
GUIDES = [
    "guides/how-much-can-i-borrow-commercial-property",
    "guides/what-happens-when-a-commercial-facility-expires",
    "guides/how-to-present-a-debt-restructure-to-a-new-lender",
    "guides/how-to-choose-a-commercial-finance-broker-newcastle",
]
CITIES = [
    "newcastle-commercial-finance", "sydney-commercial-finance", "melbourne-commercial-finance",
    "brisbane-commercial-finance", "perth-commercial-finance",
]
VOID = {"img", "br", "hr", "input", "meta", "link", "source", "wbr", "area", "col", "embed", "track"}
SKIP_TAGS = {"script", "style", "svg", "noscript", "form", "nav", "header", "footer", "button", "figure"}
# Illustrative deals, example lenders and calls to action are not facts about Lambton Capital.
SKIP_CLASS = re.compile(r"deal-card|deal-note|lender-(logo|grid|tile|name)|example-lender|hero-ask|pref-source|cta-strip|sticky|crumb|skip-link|review")
SKIP_ID = {"enquiry", "lender-panel", "lenders"}
BLOCK = {"p", "li", "h1", "h2", "h3", "h4", "tr", "summary", "dt", "dd", "div", "section"}


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.stack, self.skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            if tag == "br": self.out.append(" ")
            return
        a = dict(attrs)
        bad = tag in SKIP_TAGS or a.get("id") in SKIP_ID or bool(SKIP_CLASS.search(a.get("class") or ""))
        self.stack.append((tag, bad)); self.skip += bad
        if not self.skip:
            if tag in BLOCK: self.out.append("\n")
            if tag in ("h1", "h2", "h3"): self.out.append("## ")
            if tag in ("td", "th"): self.out.append(" | ")

    def handle_endtag(self, tag):
        while self.stack:
            t, bad = self.stack.pop(); self.skip -= bad
            if t == tag: break
        if not self.skip and tag in BLOCK: self.out.append("\n")

    def handle_data(self, data):
        if not self.skip: self.out.append(re.sub(r"\s+", " ", data))


def page(slug):
    src = (PUBLIC / f"{slug}.html").read_text(encoding="utf-8")
    p = Text(); p.feed(src[src.index("<main"):src.index("</main>")])
    seen, lines = set(), []
    for line in "".join(p.out).split("\n"):
        line = re.sub(r"\s+", " ", line).strip(" |")
        if not line or line == "##" or line in seen: continue
        seen.add(line); lines.append(line)
    return f'<page path="/{slug}">\n' + "\n".join(lines) + "\n</page>"


def main():
    slugs = CORE + PRODUCTS + GUIDES + CITIES
    pages = [page(s) for s in slugs]
    # A line repeated across many pages (fee band, tool promo) is kept once, on the first page that has it.
    count = {}
    for p in pages:
        for line in p.split("\n"): count[line] = count.get(line, 0) + 1
    seen, trimmed = set(), []
    for p in pages:
        keep = []
        for line in p.split("\n"):
            if count[line] >= 6 and line != "</page>":
                if line in seen: continue
                seen.add(line)
            keep.append(line)
        trimmed.append("\n".join(keep))
    pages = trimmed
    paths = ["/" + s for s in slugs] + [
        "/", "/privacy", "/credit-guide", "/deal-notes", "/lenders", "/guides/",
        "/commercial-lenders", "/commercial-lending-conditions", "/tools/commercial-loan-calculator"]
    sections = []
    for p, slug in zip(pages, slugs):
        lines = p.split("\n")[1:-1]
        title = next((l[3:] for l in lines if l.startswith("## ")), slug)
        cur, faq = None, False
        for line in lines:
            if line.startswith("## "):
                faq = bool(re.search(r"frequently asked|questions", line, re.I))
                cur = {"path": "/" + slug, "page": title, "head": line[3:], "text": ""}
                sections.append(cur)
            elif faq and line.endswith("?") and len(line) < 140:
                cur = {"path": "/" + slug, "page": title, "head": line, "text": ""}  # one section per question
                sections.append(cur)
            else:
                if cur is None:
                    cur = {"path": "/" + slug, "page": title, "head": title, "text": ""}; sections.append(cur)
                if len(cur["text"]) > 1800:
                    cur = dict(cur, text=""); sections.append(cur)
                cur["text"] += line + "\n"
    sections = [x for x in sections if len(x["text"]) > 60 and not x["head"].startswith("Related")]
    out = ("// Generated by data-src/chat/build_knowledge.py. Do not edit by hand.\n"
           f"export const PATHS = {json.dumps(paths)};\n"
           "export const SECTIONS = [\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in sections) + "\n];\n")
    (Path(__file__).parent / "knowledge.js").write_text(out, encoding="utf-8")
    print(len(pages), "pages,", len(sections), "sections,", len(out), "characters")


if __name__ == "__main__":
    main()
