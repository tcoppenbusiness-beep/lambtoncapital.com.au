# Lender guide (/commercial-lenders)

`lenders.json` holds every researched lender (one object per lender, fields as in the research spec). Only entries with `"include": true` are published. Values are shown exactly as written; edit the JSON, never the generated HTML.

Quarterly refresh:
1. Re-check each lender's own pages and the APRA register; update the values, `source_urls` and `checked` date (all included entries must share one date).
2. Set `include` to false for lenders that have exited or no longer publish terms.
3. Run `python3 data-src/lender-guide/build.py YYYY-MM-DD` from the repo root (the date is the page updated date and sitemap lastmod).

This regenerates `public/commercial-lenders.html`, `public/data/commercial-lenders.csv` and the `/commercial-lenders` sitemap entry. `enquiry-block.html` is the site's standard enquiry form markup, copied from the other spokes.
