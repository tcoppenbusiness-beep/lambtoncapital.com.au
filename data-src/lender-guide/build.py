#!/usr/bin/env python3
"""Build the commercial lender guide: hub, four tier pages, CSV, sitemap and llms.txt entries.

Input:  data-src/lender-guide/lenders.json   (only include=true are published)
Output: public/commercial-lenders.html                   (hub, /commercial-lenders)
        public/commercial-lenders/{banks,non-bank-lenders,private-credit,specialist-lenders}.html
        public/data/commercial-lenders.csv
        public/sitemap.xml, public/llms.txt  (hub and tier entries added or updated)

Hub chrome is copied from public/facts.html (depth 0); tier pages use a depth 1 guide page so
relative links resolve under /commercial-lenders/. Do NOT add an index.html in public/commercial-lenders/.
Run:  python3 data-src/lender-guide/build.py [YYYY-MM-DD]   (page updated date and sitemap lastmod)
"""
import csv
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PUBLIC = ROOT / "public"
SITE = "https://lambtoncapital.com.au"
SLUG = "commercial-lenders"
URL = f"{SITE}/{SLUG}"
CSV_PATH = "data/commercial-lenders.csv"
GUIDE_CHROME_SRC = "guides/what-happens-when-a-commercial-facility-expires.html"
EMAIL = "enquiries@lambtoncapital.com.au"

e = html.escape

TITLE = "Commercial lenders in Australia: who lends what | Lambton Capital"
META = ("Who lends what across Australian banks, non-banks and private credit, with published loan sizes "
        "and LVRs, each dated and sourced.")

COMPLIANCE = ("General information only. Lambton Capital is preparing to launch and isn't yet accredited with these "
              "lenders; figures can change, so check with the lender. Corrections: ")

# Tier pages. tiers = data tier values (in display order).
PAGES = [
    dict(slug="banks", cap="Banks", name="Banks", tiers=["Big four bank", "Other bank"],
         title="Banks for commercial and business loans | Lambton Capital",
         h1="Banks that make commercial loans",
         meta="Banks that publish commercial and business loan terms in Australia, with loan sizes, LVRs and sources.",
         lead=("Banks and other authorised deposit-taking institutions (ADIs) lend on standard commercial property and "
               "business loans, and often suit established borrowers with clear financials."),
         card="Deposit-taking lenders for standard commercial property and business loans.",
         qa=[("What is Lease Doc?",
              "Lease Doc is a low doc loan where the lender assesses repayment mainly from the property's lease income, "
              "instead of full financial statements. Each lender sets its own limits on loan size, LVR and property type, "
              "so check its published terms."),
             ("Why do banks ask for so many documents?",
              "Banks are regulated by APRA, the Australian Prudential Regulation Authority, and assess repayment ability and "
              "security carefully. That usually means financial statements, tax returns, bank statements and a valuation. "
              "Requirements vary by lender and loan.")],
         qa_extra=("What LVR do banks allow on commercial property?",
                   "Published maximum LVRs (loan-to-value ratios) on this page range from {min}% to {max}%, and {unpub} of {n} banks "
                   "don't publish one. The LVR a lender actually allows depends on the property type, the lease and the borrower, "
                   "so check the lender's own terms."),
         related=[("commercial-property-finance", "Commercial property loans"), ("business-finance", "Business loans"),
                  ("low-doc-commercial-loans", "Low doc commercial loans"), ("commercial-refinance", "Commercial refinance")]),
    dict(slug="non-bank-lenders", cap="Non-bank lenders", name="Non-bank lenders", tiers=["Non-bank lender"],
         title="Non-bank commercial lenders in Australia | Lambton Capital",
         h1="Non-bank commercial lenders",
         meta="Non-bank commercial lenders in Australia, with published loan sizes, LVRs and low doc terms.",
         lead=("Non-bank lenders don't take deposits and often have more flexible policy, such as for low doc, bridging "
               "or construction loans."),
         card="Lenders without deposits, often with more flexible policy on low doc and bridging.",
         qa=[("What is a non-bank lender?",
              "A non-bank lender makes loans without taking deposits. It funds loans from sources such as warehouse "
              "facilities, investors or its own capital. Many focus on specific loan types, such as low doc, bridging "
              "or construction."),
             ("Are non-bank lenders regulated?",
              "Non-bank lenders are not authorised deposit-taking institutions, so APRA does not supervise them as it does "
              "banks. Other laws can still apply, including credit licensing through ASIC, the Australian Securities and "
              "Investments Commission, for regulated credit. Ask the lender what applies to its loan.")],
         qa_extra=("What LVR do non-bank lenders allow?",
                   "Published maximum LVRs (loan-to-value ratios) on this page range from {min}% to {max}%, and {unpub} of {n} "
                   "non-bank lenders don't publish one. The LVR a lender actually allows depends on the loan type, the property and "
                   "the borrower, so check the lender's own terms."),
         related=[("low-doc-commercial-loans", "Low doc commercial loans"), ("commercial-bridging-loans", "Commercial bridging loans"),
                  ("construction-finance", "Commercial construction loans"), ("commercial-property-finance", "Commercial property loans")]),
    dict(slug="private-credit", cap="Private credit and property debt funds", name="Private credit", tiers=["Private credit / real estate debt fund"],
         title="Private lenders for property and development | Lambton Capital",
         h1="Private credit and property debt funds",
         meta="Private credit and real estate debt funds in Australia, with published loan sizes, LVRs and sources.",
         lead=("Private credit and real estate debt funds lend investor money, often on short-term, development or "
               "transitional loans secured by property."),
         card="Investor-funded lenders for short-term, development and transitional property loans.",
         qa=[("What is private credit?",
              "Private credit is lending funded by investors rather than deposits. Funds lend on commercial property, "
              "development and other deals, often over shorter terms. Terms, pricing and documents vary widely between funds."),
             ("Why do some private lenders say wholesale clients only?",
              "Wholesale client is a category in the Corporations Act 2001, usually tested by net assets, income or investor "
              "type. Some funds limit who they deal with to meet their own licence and offer rules. The lender's terms say "
              "whether that applies to a loan.")],
         qa_extra=("How short are private credit loans?",
                   "Private credit loans are often measured in months rather than years. They are commonly used for bridging, "
                   "construction and residual stock loans. Terms vary by lender, so check the notes column in the table and the "
                   "lender's own published terms for each loan."),
         related=[("commercial-bridging-loans", "Commercial bridging loans"), ("development-finance", "Property development finance"),
                  ("development-land-finance", "Development land finance"), ("construction-finance", "Commercial construction loans")]),
    dict(slug="specialist-lenders", cap="Invoice, trade and asset finance lenders", name="Specialist lenders", tiers=["Specialist (invoice, trade or asset)"],
         title="Invoice, trade and asset finance lenders | Lambton Capital",
         h1="Invoice, trade and asset finance lenders",
         meta="Invoice, trade and asset finance lenders in Australia, with published limits, LVRs and sources.",
         lead=("Specialist lenders fund invoices, trade documents or equipment, where the security is the receivable, "
               "the trade or the asset itself."),
         card="Lenders for invoice, trade and asset or equipment finance.",
         qa=[("What is invoice finance?",
              "Invoice finance lets a business borrow against unpaid invoices instead of waiting for customers to pay. "
              "The lender advances part of the invoice value and is repaid when the customer pays. Terms and fees vary "
              "by lender and facility."),
             ("What is trade finance?",
              "Trade finance funds the buying or shipping of goods, often for importers and exporters. Examples include "
              "letters of credit and import loans. The goods or trade documents often form the security. Products and "
              "limits vary by lender.")],
         qa_extra=("What is asset and equipment finance?",
                   'Asset and equipment finance is a loan or lease secured by the vehicle or equipment being bought. A chattel '
                   'mortgage is one common structure. Terms, fees and eligible assets vary by lender. See our guide to '
                   '<a href="../asset-equipment-finance">asset and equipment finance</a> for more.'),
         related=[("invoice-finance", "Invoice finance"), ("trade-finance", "Trade finance"),
                  ("asset-equipment-finance", "Asset and equipment finance"), ("working-capital-finance", "Working capital finance")]),
]

HUB_RELATED = [("commercial-property-finance", "Commercial property loans"), ("business-finance", "Business loans"),
               ("commercial-bridging-loans", "Commercial bridging loans"), ("development-finance", "Property development finance"),
               ("construction-finance", "Commercial construction loans"), ("invoice-finance", "Invoice finance"),
               ("trade-finance", "Trade finance"), ("asset-equipment-finance", "Asset and equipment finance"),
               ("smsf-commercial-property-loans", "SMSF commercial property loans"),
               ("low-doc-commercial-loans", "Low doc commercial loans"),
               ("commercial-lending-conditions", "Our quarterly lending conditions data")]

CSS = """<style>
.lg-wrap{min-width:0;max-width:100%}
@media (min-width:1024px){.lg-wrap{width:min(1150px,calc(100vw - 64px));max-width:none;position:relative;left:50%;transform:translateX(-50%)}}
.lg-table{width:100%;table-layout:fixed;border-collapse:collapse;font-size:.9rem;line-height:1.45}
.lg-table th,.lg-table td{vertical-align:top;text-align:left;padding:12px 14px;overflow-wrap:anywhere;word-wrap:break-word}
.lg-table thead th{font-size:.8rem;font-weight:600;color:var(--ink-2);border-bottom:1px solid var(--rule);background:var(--surface)}
.lg-table tbody tr{border-bottom:1px solid var(--rule)}
.lg-table tbody tr:last-child{border-bottom:0}
.lg-table tbody tr:nth-child(even){background:rgba(15,42,56,.035)}
.lg-table tbody th{font-weight:400}
.lg-table strong{font-weight:600;color:var(--ink)}
.lg-sub{display:block;font-size:.8rem;color:var(--ink-2);margin-top:4px}
.lg-prod{font-size:.85rem}
.lg-src{display:block;font-size:.8rem;margin-top:6px}
.lg-src a{display:inline-block;padding:2px 4px;margin-right:2px}
.lg-cap{caption-side:top;text-align:left;font-size:.8rem;line-height:1.4;color:var(--ink-2);padding:10px 14px}
.lg-glance{max-width:820px;padding:14px 18px}
.lg-glance .label{margin:0 0 6px}
.lg-glance ul{margin:0;padding-left:18px;font-size:.9rem;line-height:1.5;color:var(--ink-2)}
.lg-crumb{font-size:14px;color:var(--ink-2)}
.lg-crumb a{color:var(--ink-2)}
.lg-links{display:flex;flex-wrap:wrap;gap:6px 18px;margin:0;padding:0;list-style:none;font-size:15px}
.lg-note{font-size:14px;line-height:1.5;color:var(--ink-2);margin:0;max-width:820px}
.lg-qa{max-width:820px}
.lg-qa .h2{font-size:22px;line-height:1.3}
.lg-bul{margin:0;padding-left:20px;font-size:15px;line-height:1.6;color:var(--ink-2)}
@media (max-width:720px){
.lg-table,.lg-table tbody,.lg-table tr,.lg-table td,.lg-table th{display:block;width:auto}
.lg-table thead{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)}
.lg-table colgroup{display:none}
.lg-table tbody tr{padding:12px 4px;background:none!important;border-bottom:1px solid var(--rule)}
.lg-table td::before{content:attr(data-label);display:block;font-size:.75rem;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--ink-2);margin-bottom:2px}
.lg-table td,.lg-table th{padding:6px 12px}
.lg-table tbody th{padding-top:2px;font-size:1rem}
}
</style>"""

CTA_STRIP = """
  <section class="cta-strip">
    <div class="wrap">
      <div class="cta-strip-inner">
        <div>
          <p class="cta-strip-title">Not sure which lender type fits your deal?</p>
          <p class="cta-strip-text">Tell us the deal and we'll tell you which lenders are likely to look at it. General information only, no obligation.</p>
        </div>
        <a href="#enquiry" class="btn btn-primary" data-cta="mid">Get a deal assessment</a>
      </div>
    </div>
  </section>

  <section class="section-tight">
    <div class="wrap stack">"""

STICKY = '<div class="sticky-bar" id="stickyBar">\n  <a href="#enquiry" class="btn btn-primary btn-block" id="stickyCta">Get assessed</a>\n</div>\n\n'


def human(iso):
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%B %Y')}"


def chrome(depth):
    src = (PUBLIC / ("facts.html" if depth == 0 else GUIDE_CHROME_SRC)).read_text()
    gtm = src[src.index("<!-- Google Tag Manager -->"):src.index("<!-- End Google Tag Manager -->") + len("<!-- End Google Tag Manager -->")]
    body = src[src.index(f'<body data-depth="{depth}">'):src.index("</header>") + len("</header>")]
    footer = src[src.index('<footer class="site-footer">'):]
    if depth == 0:
        # facts.html has no form, so its header CTAs point at the contact page; this hub has a form
        body = re.sub(r'<a href="contact" class="btn btn-primary (header-cta(?:-mobile)?)">',
                      r'<a href="#enquiry" class="btn btn-primary \1" data-cta="header">', body)
        if 'id="stickyBar"' not in footer:
            footer = footer.replace('<script src="js/form.js', STICKY + '<script src="js/form.js', 1)
    return gtm, body, footer


def load():
    data = json.loads((HERE / "lenders.json").read_text())
    return [x for x in data if x.get("include")]


def build_csv(rows):
    (PUBLIC / "data").mkdir(exist_ok=True)
    fields = ["lender", "tier", "adi", "products", "loan_size", "max_lvr", "low_doc", "states",
              "notes", "source_urls", "checked"]
    with open(PUBLIC / CSV_PATH, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(fields)
        for r in rows:
            w.writerow([r["lender"], r["tier"], r["adi"], "; ".join(r["products"]), r["loan_size"],
                        r["max_lvr"], r["low_doc"], r["states"], r["notes"], " ".join(r["source_urls"]),
                        r["checked"]])


def page_rows(rows, page):
    return [r for t in page["tiers"] for r in rows if r["tier"] == t]


def lvr_stats(prows):
    vals = []
    for r in prows:
        if r["max_lvr"].startswith("Not published"):
            continue
        pcts = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*%", r["max_lvr"])]
        if pcts:
            vals.append(max(pcts))
    f = lambda v: str(int(v)) if v == int(v) else str(v)
    return dict(n=len(prows), k=len(vals), unpub=len(prows) - len(vals),
                min=f(min(vals)) if vals else "", max=f(max(vals)) if vals else "")


def glance_bullets(prows):
    st = lvr_stats(prows)
    n, k = st["n"], st["k"]
    out = [f"{n} lenders listed."]
    if k < 2:
        out.append(f"{k} of {n} lenders publish a maximum LVR.")
    else:
        out.append(f"Published maximum LVRs range from {st['min']}% to {st['max']}% ({k} of {n} lenders publish one).")
    y = sum(1 for r in prows if r["low_doc"].startswith("Yes"))
    out.append(f"{y} of {n} {'offers' if y == 1 else 'offer'} low doc or Lease Doc options.")
    return out


def glance_html(prows):
    lis = "".join(f"<li>{e(b)}</li>" for b in glance_bullets(prows))
    return f'<div class="card lg-glance stack" style="gap:6px"><p class="label">At a glance</p><ul>{lis}</ul></div>'


def table(prows, caption):
    trs = []
    for r in prows:
        links = " ".join(
            f'<a href="{e(u)}" rel="nofollow noopener" target="_blank" aria-label="Source {i} for {e(r["lender"])}">[{i}]</a>'
            for i, u in enumerate(r["source_urls"], 1))
        sub = ""
        if r["notes"]:
            sub += f'<span class="lg-sub">{e(r["notes"])}</span>'
        if r["states"] != "Not published":
            sub += f'<span class="lg-sub">Lends: {e(r["states"])}</span>'
        trs.append(
            f'<tr><th scope="row"><strong>{e(r["lender"])}</strong>{sub}</th>'
            f'<td class="lg-prod" data-label="Products">{e(", ".join(r["products"]))}</td>'
            f'<td data-label="Published loan size">{e(r["loan_size"])}</td>'
            f'<td data-label="Max LVR">{e(r["max_lvr"])}</td>'
            f'<td data-label="Low doc">{e(r["low_doc"])}<span class="lg-src">{links}</span></td></tr>')
    cols = "".join(f'<col style="width:{w}%">' for w in (30, 20, 22, 16, 12))
    head = ('<thead><tr><th scope="col">Lender</th><th scope="col">Products</th><th scope="col">Published loan size</th>'
            '<th scope="col">Max LVR</th><th scope="col">Low doc and sources</th></tr></thead>')
    return (glance_html(prows) + f'<div class="card card-flush lg-wrap"><table class="lg-table"><caption class="lg-cap">{e(caption)}</caption><colgroup>{cols}</colgroup>{head}'
            f'<tbody>{"".join(trs)}</tbody></table></div>')


def head_html(gtm, title, meta, canonical, css_prefix, ld):
    assert 50 <= len(title) <= 65, (len(title), title)
    assert len(meta) <= 155, len(meta)
    return f"""<!doctype html>
<html lang="en-AU">
<head>
{gtm}
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="/favicon.ico?v=2" sizes="48x48">
<link rel="icon" href="/favicon.svg?v=2" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png?v=2">
<link rel="manifest" href="/site.webmanifest">
<meta name="theme-color" content="#0F2A38">
<title>{e(title)}</title>
<meta name="description" content="{e(meta)}">
<link rel="canonical" href="{canonical}">
<meta property="og:title" content="{e(title)}">
<meta property="og:url" content="{canonical}">
<meta property="og:description" content="{e(meta)}">
<meta property="og:image" content="{SITE}/img/og-lambton-capital.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:type" content="article">
<meta property="og:locale" content="en_AU">
<meta name="twitter:card" content="summary_large_image">
<link rel="preload" href="/fonts/ibm-plex-sans-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/ibm-plex-serif-latin-600-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/ibm-plex-sans-latin-600-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{css_prefix}css/site.css?v=20261210i">
{CSS}
{ld}</head>
"""


def ld_block(objs):
    return "".join(f'<script type="application/ld+json">\n{json.dumps(o, indent=1, ensure_ascii=False)}\n</script>\n' for o in objs)


ORG = {"@type": "Organization", "@id": f"{SITE}/#org", "name": "Lambton Capital Pty Ltd", "url": f"{SITE}/"}


def article(headline, desc, url, updated):
    return {
        "@context": "https://schema.org", "@type": "Article", "headline": headline,
        "description": desc, "url": url, "datePublished": updated, "dateModified": updated, "inLanguage": "en-AU",
        "author": {"@type": "Person", "@id": f"{SITE}/#founder", "name": "Thomas Coppen", "url": f"{SITE}/about"},
        "publisher": ORG, "isPartOf": {"@type": "WebSite", "url": f"{SITE}/"},
        "about": "Commercial and business lenders in Australia"}


def tail(enquiry, pref, updated, updated_h, footer, prefix):
    return f"""
  {enquiry}

</main>

{pref}

  <section class="reviewed-section" aria-label="Page review">
    <div class="wrap">
      <p class="reviewed-by">Reviewed by <a href="{prefix}about">Thomas Coppen</a>, Founder · Updated <time datetime="{updated}">{e(updated_h)}</time></p>
    </div>
  </section>

{footer}"""


def links_ul(items, prefix):
    return '<ul class="lg-links">' + "".join(f'<li><a href="{prefix}{h}">{e(t)}</a></li>' for h, t in items) + "</ul>"


def build_hub(rows, updated):
    gtm, body, footer = chrome(0)
    enquiry, pref = (HERE / "enquiry-block.html").read_text().strip().split("\n\n", 1)
    n = len(rows)
    checked_h, updated_h = human(max(r["checked"] for r in rows)), human(updated)
    art = article("Commercial lenders in Australia", META, URL, updated)
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
        {"@type": "ListItem", "position": 2, "name": "Commercial lenders in Australia", "item": URL}]}
    il = {"@context": "https://schema.org", "@type": "ItemList", "name": "Commercial lenders by type",
          "numberOfItems": len(PAGES),
          "itemListElement": [{"@type": "ListItem", "position": i, "name": p["name"], "url": f"{URL}/{p['slug']}"}
                              for i, p in enumerate(PAGES, 1)]}
    ds = {"@context": "https://schema.org", "@type": "Dataset",
          "name": "Australian commercial lenders: published loan sizes, LVRs and products",
          "description": ("Who lends what across Australian banks, non-bank lenders, private credit funds and specialist "
                          "lenders, using figures each lender publishes on its own website, with source links and check date."),
          "url": URL, "creator": ORG, "publisher": ORG, "dateModified": updated,
          "spatialCoverage": {"@type": "Place", "name": "Australia"},
          "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True,
          "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{SITE}/{CSV_PATH}"}]}
    cards = []
    for p in PAGES:
        pr = page_rows(rows, p)
        names = ", ".join(r["lender"] for r in pr[:4])
        cards.append(
            f'<div class="card stack" style="gap:10px"><h2 class="h3"><a href="{SLUG}/{p["slug"]}">{e(p["name"])}</a></h2>'
            f'<p class="body-sm"><strong>{len(pr)} lenders</strong></p><p class="body-sm">{e(p["card"])}</p>'
            f'<p class="body-sm">e.g. {e(names)}</p></div>')
    page = head_html(gtm, TITLE, META, URL, "", ld_block([art, bc, il, ds])) + body + f"""

<main id="main">

  <section class="section-tight">
    <div class="wrap stack">
      <h1 class="h1">Commercial lenders in Australia</h1>
      <p class="lead max-820">We list {n} lenders, grouped by type. Figures come from each lender's own website, checked {e(checked_h)}.</p>
      <p class="body-sm">{n} lenders across {len(PAGES)} groups; checked {e(checked_h)}.</p>
      <p class="lg-note">{e(COMPLIANCE)}<a href="mailto:{EMAIL}">{EMAIL}</a></p>
      <div class="grid-2">{"".join(cards)}</div>
      <div class="stack" style="gap:10px">
        <p class="label">How to read the tables</p>
        <ul class="lg-bul">
          <li><strong>Not published:</strong> the lender doesn't state it online.</li>
          <li><strong>LVR:</strong> loan-to-value ratio, the loan as a share of property value.</li>
          <li><strong>Lease Doc or low doc:</strong> assessed on less than full financials.</li>
          <li><strong>ADI:</strong> authorised deposit-taking institution, regulated by APRA.</li>
        </ul>
      </div>
      <div class="stack" style="gap:10px">
        <p class="body-sm"><a class="btn btn-secondary" href="{CSV_PATH}" download>Download the lender table (CSV)</a></p>
        <p class="lg-note">Licence: <a href="https://creativecommons.org/licenses/by/4.0/" rel="noopener">CC BY 4.0</a>. Cite Lambton Capital, "Commercial lenders in Australia", {e(updated_h)}.</p>
        <p class="lg-note"><strong>Method:</strong> lenders' own websites and the APRA register, refreshed quarterly.</p>
      </div>
    </div>
  </section>
""" + CTA_STRIP + f"""
      <div class="stack" style="gap:10px">
        <p class="label">Related loan pages</p>
        {links_ul(HUB_RELATED, "")}
      </div>
    </div>
  </section>
""" + tail(enquiry, pref, updated, updated_h, footer, "")
    (PUBLIC / f"{SLUG}.html").write_text(page)


def build_tier(rows, p, updated):
    gtm, body, footer = chrome(1)
    enquiry, pref = (HERE / "enquiry-block.html").read_text().strip().split("\n\n", 1)
    updated_h = human(updated)
    url = f"{URL}/{p['slug']}"
    pr = page_rows(rows, p)
    art = article(p["h1"], p["meta"], url, updated)
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
        {"@type": "ListItem", "position": 2, "name": "Commercial lenders", "item": URL},
        {"@type": "ListItem", "position": 3, "name": p["name"], "item": url}]}
    il = {"@context": "https://schema.org", "@type": "ItemList", "name": p["h1"], "numberOfItems": len(pr),
          "itemListElement": [{"@type": "ListItem", "position": i, "name": r["lender"]} for i, r in enumerate(pr, 1)]}
    checked_h = human(max(r["checked"] for r in rows))
    caption = f'{p["cap"]} making commercial and business loans in Australia, checked {checked_h}. Source: each lender\'s own website.'
    st = lvr_stats(pr)
    qq, qa_txt = p["qa_extra"]
    qa_all = list(p["qa"]) + [(qq, qa_txt.format(**st) if "{" in qa_txt else qa_txt)]
    qa = "".join(f'<div class="lg-qa stack" style="gap:8px"><h2 class="h2">{e(q)}</h2><p class="body-sm">{a if "<a " in a else e(a)}</p></div>'
                 for q, a in qa_all)
    others = [(o["slug"], o["name"]) for o in PAGES if o is not p]
    others.insert(0, ("../commercial-lenders", "All commercial lenders"))
    page = head_html(gtm, p["title"], p["meta"], url, "../", ld_block([art, bc, il])) + body + f"""

<main id="main">

  <section class="section-tight">
    <div class="wrap stack">
      <nav class="lg-crumb" aria-label="Breadcrumb"><a href="../">Home</a> &gt; <a href="../{SLUG}">Commercial lenders</a> &gt; {e(p["name"])}</nav>
      <h1 class="h1">{e(p["h1"])}</h1>
      <p class="lead max-820">{e(p["lead"])}</p>
      <p class="lg-note">{e(COMPLIANCE)}<a href="mailto:{EMAIL}">{EMAIL}</a></p>
      {table(pr, caption)}
      {qa}
    </div>
  </section>
""" + CTA_STRIP + f"""
      <div class="stack" style="gap:10px">
        <p class="label">Other lender types</p>
        {links_ul(others, "")}
      </div>
      <div class="stack" style="gap:10px">
        <p class="label">Related loan pages</p>
        {links_ul(p["related"], "../")}
      </div>
    </div>
  </section>
""" + tail(enquiry, pref, updated, updated_h, footer, "../")
    (PUBLIC / SLUG).mkdir(exist_ok=True)
    (PUBLIC / SLUG / f"{p['slug']}.html").write_text(page)
    return len(pr)


def update_sitemap(updated):
    p = PUBLIC / "sitemap.xml"
    s = p.read_text()
    for u in [URL] + [f"{URL}/{pg['slug']}" for pg in PAGES]:
        entry = f"  <url><loc>{u}</loc><lastmod>{updated}</lastmod></url>\n"
        pat = re.compile(r"  <url><loc>" + re.escape(u) + r"</loc>.*?</url>\n")
        if pat.search(s):
            s = pat.sub(entry, s)
        else:
            anchor = f"  <url><loc>{SITE}/commercial-lending-conditions</loc>"
            assert anchor in s
            s = s.replace(anchor, entry + anchor, 1)
    p.write_text(s)


def update_llms(n):
    p = PUBLIC / "llms.txt"
    orig = p.read_text().split("\n")
    idx = next(i for i, l in enumerate(orig) if "/commercial-lenders" in l)
    new = [f"- [Commercial lenders in Australia: who lends what]({URL}): {n} banks, non-bank lenders, private credit funds and "
           f"specialist lenders by type, with the loan sizes, LVRs and products each publishes, dated and sourced; "
           f"CSV at {SITE}/{CSV_PATH}; free to cite under CC BY 4.0"]
    for pg in PAGES:
        new.append(f"- [{pg['h1']}]({URL}/{pg['slug']}): {pg['meta']}")
    out = [l for l in orig if "/commercial-lenders" not in l]
    out[idx:idx] = new
    p.write_text("\n".join(out))


if __name__ == "__main__":
    updated = sys.argv[1] if len(sys.argv) > 1 else "2026-12-05"
    rows = load()
    build_csv(rows)
    build_hub(rows, updated)
    counts = {p["slug"]: build_tier(rows, p, updated) for p in PAGES}
    assert sum(counts.values()) == len(rows), counts
    update_sitemap(updated)
    update_llms(len(rows))
    for pg in PAGES:
        print(pg["slug"], glance_bullets(page_rows(rows, pg)))
    print(f"Built hub + tier pages for {len(rows)} lenders; per page: {counts}")
