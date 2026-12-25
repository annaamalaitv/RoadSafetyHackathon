"""Render docs/*.md to PDF with one house style (needs Chrome/Chromium + playwright).

    python scripts/build_docs.py docs/idea_submission.md
"""
import asyncio
import os
import sys

import markdown

CSS = """
@page { size: A4; margin: 14mm 16mm 14mm 16mm; }
body { font: 10.3pt/1.42 "Segoe UI", system-ui, sans-serif; color: #1d1d1b; }
h1 { font: 700 26pt/1.05 Georgia, serif; margin: 0 0 2mm; }
h1::before { content: "SPEEDGAP"; display: block; font: 800 8.5pt system-ui; letter-spacing: .12em;
             background: #e8a317; width: max-content; padding: 1px 6px; margin-bottom: 3mm; }
h3 { font: 400 13pt Georgia, serif; margin: 0 0 3mm; color: #444; }
h2 { font: 700 12.5pt Georgia, serif; border-bottom: 2px solid #1d1d1b; padding-bottom: 1mm; margin: 5mm 0 2mm;
     break-after: avoid; }
p, li { margin: 1.2mm 0; }
ul, ol { padding-left: 5.5mm; margin: 1mm 0; }
hr { border: 0; border-top: 1px solid #ddd5c3; margin: 3mm 0; }
strong { font-weight: 650; }
em { color: #333; }
code { font-size: 9.5pt; background: #f3efe5; padding: 0 3px; border-radius: 3px; }
table { border-collapse: collapse; width: 100%; font-size: 9.6pt; margin: 2mm 0; }
th, td { border-bottom: 1px solid #ddd5c3; padding: 1.4mm 2mm; text-align: left; vertical-align: top; }
th { color: #6b6a64; font-weight: 600; }
img { max-width: 100%; }
"""


async def to_pdf(html_path, pdf_path):
    from playwright.async_api import async_playwright
    exe = next((p for p in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser") if os.path.exists(p)), None)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else await p.chromium.launch()
        pg = await b.new_page()
        await pg.goto("file://" + os.path.abspath(html_path))
        await pg.pdf(path=pdf_path, format="A4", print_background=True, prefer_css_page_size=True)
        await b.close()


def build(md_path, out_dir="docs/pdf"):
    os.makedirs(out_dir, exist_ok=True)
    body = markdown.markdown(open(md_path, encoding="utf-8").read(), extensions=["tables", "sane_lists"])
    base = os.path.splitext(os.path.basename(md_path))[0]
    html_path = os.path.join(out_dir, base + ".html")
    open(html_path, "w", encoding="utf-8").write(f"<!doctype html><meta charset=utf-8><style>{CSS}</style>{body}")
    pdf = os.path.join(out_dir, base + ".pdf")
    asyncio.run(to_pdf(html_path, pdf))
    os.remove(html_path)
    return pdf


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(build(p))
