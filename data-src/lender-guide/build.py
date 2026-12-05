#!/usr/bin/env python3
"""Build the 'Commercial lenders in Australia' page, CSV and sitemap entry.

Input:  data-src/lender-guide/lenders.json   (all researched lenders; only include=true are published)
Output: public/commercial-lenders.html
        public/data/commercial-lenders.csv
        public/sitemap.xml  (adds or updates the /commercial-lenders entry)

Header and footer are copied from public/facts.html so the page matches the rest of the site.
Run from anywhere:  python3 data-src/lender-guide/build.py [YYYY-MM-DD]
The optional date is the sitemap lastmod and the page 'updated' date (default 2026-12-05).
The checked date shown on the page is taken from the lender records (all share one date).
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

e = html.escape

TIERS = [  # (data tier value, section id, H2)
    ("Big four bank", "big-four-banks", "Big four banks"),
    ("Other bank", "other-banks", "Other banks"),
    ("Non-bank lender", "non-bank-lenders", "Non-bank lenders"),
    ("Private credit / real estate debt fund", "private-credit", "Private credit and real estate debt funds"),
    ("Specialist (invoice, trade or asset)", "specialist-lenders", "Specialist invoice, trade and asset lenders"),
]

TITLE = "Commercial lenders in Australia: who lends what | Lambton Capital"
META = ("Who lends what across Australian banks, non-banks and private credit, with published loan sizes "
        "and LVRs, each dated and sourced.")


def human(iso):
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%B %Y')}"


def chrome():
    src = (PUBLIC / "facts.html").read_text()
    gtm = src[src.index("<!-- Google Tag Manager -->"):src.index("<!-- End Google Tag Manager -->") + len("<!-- End Google Tag Manager -->")]
    body = src[src.index('<body data-depth="0">'):src.index("</header>") + len("</header>")]
    footer = src[src.index('<footer class="site-footer">'):]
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


def table(rows, tier):
    trs = []
    for r in (x for x in rows if x["tier"] == tier):
        links = " ".join(
            f'<a href="{e(u)}" rel="nofollow noopener" target="_blank" aria-label="Source {i} for {e(r["lender"])}">{i}</a>'
            for i, u in enumerate(r["source_urls"], 1))
        trs.append(
            f'<tr><th scope="row">{e(r["lender"])}</th><td>{e("; ".join(r["products"]))}</td>'
            f'<td>{e(r["loan_size"])}</td><td>{e(r["max_lvr"])}</td><td>{e(r["low_doc"])}</td>'
            f'<td>{e(r["states"])}</td><td>{e(r["notes"])}</td><td class="lg-src">{links}</td></tr>')
    head = ("<thead><tr><th scope=\"col\">Lender</th><th scope=\"col\">Products</th><th scope=\"col\">Published loan size</th>"
            "<th scope=\"col\">Published max LVR</th><th scope=\"col\">Low doc</th><th scope=\"col\">Where it lends</th>"
            "<th scope=\"col\">Notes</th><th scope=\"col\">Source</th></tr></thead>")
    return (f'<div class="card card-flush table-scroll lg-wrap"><table class="lg-table">{head}'
            f'<tbody>{"".join(trs)}</tbody></table></div>'), len(trs)


def build_page(rows, updated):
    gtm, body, footer = chrome()
    enquiry, pref = (HERE / "enquiry-block.html").read_text().strip().split("\n\n", 1)
    n = len(rows)
    checked = rows[0]["checked"]
    assert all(r["checked"] == checked for r in rows), "mixed checked dates"
    checked_h, updated_h = human(checked), human(updated)
    assert 50 <= len(TITLE) <= 65, len(TITLE)
    assert len(META) <= 155, len(META)

    org = {"@type": "Organization", "@id": f"{SITE}/#org", "name": "Lambton Capital Pty Ltd", "url": f"{SITE}/"}
    article = {
        "@context": "https://schema.org", "@type": "Article", "headline": "Commercial lenders in Australia",
        "description": META, "url": URL, "datePublished": updated, "dateModified": updated, "inLanguage": "en-AU",
        "author": {"@type": "Person", "@id": f"{SITE}/#founder", "name": "Thomas Coppen", "url": f"{SITE}/about"},
        "publisher": org, "isPartOf": {"@type": "WebSite", "url": f"{SITE}/"},
        "about": "Commercial and business lenders in Australia",
    }
    breadcrumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
        {"@type": "ListItem", "position": 2, "name": "Commercial lenders in Australia", "item": URL}]}
    ordered = [r for t, _, _ in TIERS for r in rows if r["tier"] == t]
    itemlist = {"@context": "https://schema.org", "@type": "ItemList",
                "name": "Australian commercial and business lenders", "numberOfItems": len(ordered),
                "itemListElement": [{"@type": "ListItem", "position": i, "name": r["lender"]}
                                    for i, r in enumerate(ordered, 1)]}
    dataset = {
        "@context": "https://schema.org", "@type": "Dataset",
        "name": "Australian commercial lenders: published loan sizes, LVRs and products",
        "description": ("Who lends what across Australian banks, non-bank lenders, private credit funds and specialist "
                        "lenders, using figures each lender publishes on its own website, with source links and check date."),
        "url": URL, "creator": org, "publisher": org, "dateModified": updated,
        "spatialCoverage": {"@type": "Place", "name": "Australia"},
        "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True,
        "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{SITE}/{CSV_PATH}"}],
    }
    ld = "".join(f'<script type="application/ld+json">\n{json.dumps(o, indent=1, ensure_ascii=False)}\n</script>\n'
                 for o in (article, breadcrumb, itemlist, dataset))

    toc_items = [("what-types", "What types of commercial lenders are there?"),
                 ("how-to-read", "How do you read this table?")]
    toc_items += [(sid, h2) for _, sid, h2 in TIERS]
    toc_items += [("bank-or-non-bank", "When is a bank the better fit, and when is a non-bank or private lender?"),
                  ("how-brokers-use", "How a broker uses a lender list like this"),
                  ("related", "Related loan pages"), ("data", "Download the data and method")]
    toc = "".join(f'<li><a href="#{i}">{e(t)}</a></li>' for i, t in toc_items)

    tier_sections, counts = [], {}
    for k, (tier, sid, h2) in enumerate(TIERS):
        tbl, c = table(rows, tier)
        counts[h2] = c
        tier_sections.append(
            f'<section{" class=\"section-alt\"" if k % 2 == 0 else ""}><div class="wrap stack">'
            f'<h2 class="h2" id="{sid}">{e(h2)}</h2>'
            f'<p class="body-sm ink-2">{c} {"lender" if c == 1 else "lenders"}. Scroll sideways on small screens.</p>{tbl}</div></section>')

    related = [("commercial-property-finance", "commercial property loans"), ("business-finance", "business loans"),
               ("commercial-bridging-loans", "commercial bridging loans"), ("development-finance", "property development finance"),
               ("construction-finance", "commercial construction loans"), ("invoice-finance", "invoice finance"),
               ("trade-finance", "trade finance"), ("asset-equipment-finance", "asset and equipment finance"),
               ("smsf-commercial-property-loans", "SMSF commercial property loans"),
               ("low-doc-commercial-loans", "low doc commercial loans"),
               ("commercial-lending-conditions", "our quarterly lending conditions data")]
    related_html = "".join(f'<li><a href="{h}">{e(t[0].upper() + t[1:])}</a></li>' for h, t in related)

    page = f"""<!doctype html>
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
<title>{e(TITLE)}</title>
<meta name="description" content="{e(META)}">
<link rel="canonical" href="{URL}">
<meta property="og:title" content="{e(TITLE)}">
<meta property="og:description" content="{e(META)}">
<meta property="og:image" content="{SITE}/img/og-lambton-capital.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:type" content="article">
<meta property="og:locale" content="en_AU">
<meta name="twitter:card" content="summary_large_image">
<link rel="preload" href="/fonts/ibm-plex-sans-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/ibm-plex-serif-latin-600-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/ibm-plex-sans-latin-600-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="css/site.css">
<style>.lg-wrap{{min-width:0;max-width:100%}} .lg-table{{min-width:1180px}} .lg-table th,.lg-table td{{vertical-align:top;font-size:14px;padding:12px 14px}} .lg-table tbody th{{font-weight:600;white-space:nowrap}} .lg-src a{{margin-right:8px}} .toc-list{{columns:2;column-gap:32px}} @media (max-width:700px){{.toc-list{{columns:1}}}}</style>
{ld}</head>
{body}

<main id="main">

  <section class="section-tight">
    <div class="wrap stack">
      <p class="eyebrow">Lender guide · checked {e(checked_h)}</p>
      <h1 class="h1">Commercial lenders in Australia</h1>
      <p class="lead max-820">This page lists {n} Australian lenders that make commercial and business loans, grouped by type, with the loan sizes, LVRs and products each publishes on its own website. Checked {e(checked_h)}.</p>
      <p class="prelaunch-note max-820"><strong>General information only, not a recommendation.</strong> Figures are what each lender publishes and can change; check with the lender. Lambton Capital is preparing to launch and is not yet accredited with any lender listed, so a listing does not mean we can arrange a loan with that lender. Spotted an error? Email <a href="mailto:enquiries@lambtoncapital.com.au">enquiries@lambtoncapital.com.au</a>.</p>
      <nav aria-label="Contents" class="max-820"><p class="label">Contents</p><ul class="scan-list toc-list">{toc}</ul></nav>
    </div>
  </section>

  <section>
    <div class="wrap stack">
      <h2 class="h2" id="what-types">What types of commercial lenders are there?</h2>
      <p class="answer-first">Australian commercial lenders fall into four broad groups, and each tends to suit a different kind of deal.</p>
      <ul class="scan-list">
        <li><strong>Banks.</strong> Banks and other authorised deposit-taking institutions (ADIs) are regulated by APRA, the Australian Prudential Regulation Authority. They typically lend to established borrowers on standard commercial property and business loans.</li>
        <li><strong>Non-bank lenders.</strong> They do not take deposits and often have more flexible policy, such as for low doc, bridging or construction loans.</li>
        <li><strong>Private credit and real estate debt funds.</strong> They lend investor money, commonly on short-term, development or transitional loans secured by property.</li>
        <li><strong>Specialist lenders.</strong> They focus on invoice, trade or asset and equipment finance, where the security is receivables, trade documents or the asset itself.</li>
      </ul>
    </div>
  </section>

  <section class="section-alt">
    <div class="wrap stack">
      <h2 class="h2" id="how-to-read">How do you read this table?</h2>
      <p class="answer-first">Each row shows only what the lender states on its own website, so gaps are common and are not a sign a lender cannot do something.</p>
      <ul class="scan-list">
        <li><strong>Not published.</strong> The lender does not state it publicly. "Not checked (site unreachable)" means we could not load its site.</li>
        <li><strong>LVR.</strong> Loan-to-value ratio: the loan as a percentage of the property's value. Max LVR is the highest figure the lender states.</li>
        <li><strong>Low doc.</strong> Lending assessed on less than full financial statements. Lease doc loans use the property's lease income to support the loan.</li>
        <li><strong>ADI.</strong> Authorised deposit-taking institution, a bank, building society or credit union on the APRA register.</li>
      </ul>
    </div>
  </section>

{"".join(tier_sections)}

  <section>
    <div class="wrap stack">
      <h2 class="h2" id="bank-or-non-bank">When is a bank the better fit, and when is a non-bank or private lender?</h2>
      <p class="answer-first">It depends on the property, your documents, the timing and how the loan will be repaid, so neither type is better for everyone.</p>
      <p class="body max-820">Banks often suit established borrowers with clear financials, standard security and a longer-term need. Non-bank and private lenders often have more flexible policy, for example on bridging, development, or limited documents, but terms can be shorter and costs can be higher. Many borrowers use both over time, such as a short-term loan first and a refinance to a bank later. This is general information, not a recommendation.</p>
    </div>
  </section>

  <section class="section-alt">
    <div class="wrap stack">
      <h2 class="h2" id="how-brokers-use">How a broker uses a lender list like this</h2>
      <p class="answer-first">A broker compares each lender's policy against your deal, across banks, non-banks and private lenders, then explains the options.</p>
      <p class="body max-820">We look at loan size, LVR, property type, documents and timing, and a list like this is a starting point rather than a shortlist or an offer. We disclose our commission before you sign; see <a href="fees">how we're paid</a>. For the steps from first enquiry to settlement, see <a href="how-it-works">how it works</a>.</p>
    </div>
  </section>

  <section>
    <div class="wrap stack">
      <h2 class="h2" id="related">Related loan pages</h2>
      <p class="answer-first">Each loan type below has its own page with how it works, what lenders ask for and where it fits.</p>
      <ul class="scan-list">{related_html}</ul>
    </div>
  </section>

  <section class="section-alt">
    <div class="wrap stack">
      <h2 class="h2" id="data">Download the data and method</h2>
      <p class="body max-820"><a class="btn btn-secondary" href="{CSV_PATH}" download>Download the lender table (CSV)</a></p>
      <p class="body-sm max-820">Licence: the compiled table is free to use under <a href="https://creativecommons.org/licenses/by/4.0/" rel="noopener">CC BY 4.0</a>. Please cite Lambton Capital, "Commercial lenders in Australia", {e(updated_h)}, lambtoncapital.com.au/{SLUG}. Lender names and figures remain those of each lender.</p>
      <p class="body-sm max-820"><strong>Method.</strong> Sources are the lenders' own websites and the APRA register of authorised deposit-taking institutions. Checked {e(checked_h)}; refreshed quarterly. Lenders that have exited or do not publish their terms are not listed.</p>
    </div>
  </section>

  <section class="cta-strip">
    <div class="wrap">
      <div class="cta-strip-inner">
        <div>
          <p class="cta-strip-title">Want your deal compared against lender policy?</p>
          <p class="cta-strip-text">Five short questions, about 2 minutes. Early enquiries get a written reply within two business days.</p>
        </div>
        <a href="#enquiry" class="btn btn-primary" data-cta="mid">Get a deal assessment</a>
      </div>
    </div>
  </section>

  {enquiry}

</main>

{pref}

  <section class="reviewed-section" aria-label="Page review">
    <div class="wrap">
      <p class="reviewed-by">Reviewed by <a href="about">Thomas Coppen</a>, Founder · Updated <time datetime="{updated}">{e(updated_h)}</time></p>
    </div>
  </section>

{footer}"""
    (PUBLIC / f"{SLUG}.html").write_text(page)
    return counts


def update_sitemap(updated):
    p = PUBLIC / "sitemap.xml"
    s = p.read_text()
    entry = f"  <url><loc>{URL}</loc><lastmod>{updated}</lastmod></url>\n"
    pat = re.compile(r"  <url><loc>" + re.escape(URL) + r"</loc>.*?</url>\n")
    if pat.search(s):
        s = pat.sub(entry, s)
    else:
        anchor = f"  <url><loc>{SITE}/commercial-lending-conditions</loc>"
        s = s.replace(anchor, entry + anchor, 1)
    p.write_text(s)


if __name__ == "__main__":
    updated = sys.argv[1] if len(sys.argv) > 1 else "2026-12-05"
    rows = load()
    build_csv(rows)
    counts = build_page(rows, updated)
    update_sitemap(updated)
    print(f"Built {SLUG}.html with {len(rows)} lenders; per tier: {counts}")
