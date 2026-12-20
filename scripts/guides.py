"""Refresh selected public IRS instructions for the demo."""

import json
from pathlib import Path

import httpx
import pymupdf

out = []
for form in ["i1040sb", "i1040sd", "i1040sc", "i1040se"]:
    url = f"https://www.irs.gov/pub/irs-prior/{form}--2025.pdf"
    r = httpx.get(url, follow_redirects=True, timeout=30)
    print(form, r.status_code)
    if not r.content.startswith(b"%PDF"):
        continue
    with pymupdf.open(stream=r.content, filetype="pdf") as doc:
        pages = [p.get_text().strip() for p in list(doc)[:2]]
        if "2025" in pages[0]:
            out.append(
                dict(name="IRS " + form.upper() + " instructions", pages=pages, url=url)
            )
if len(out) != 4:
    raise RuntimeError("Incomplete refresh, existing excerpts retained")
if out:
    Path("data/guides.json").write_text(json.dumps(out, indent=2))
