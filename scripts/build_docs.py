"""Render docs/*.md to PDF with one house style (needs Chrome/Chromium + playwright).

    python scripts/build_docs.py docs/idea_submission.md
"""
import asyncio
import os
import sys

import markdown

CSS = """
@page { size: A4; margin: 17mm 18mm 17mm 18mm; }
body { font: 10.2pt/1.42 Georgia, "Times New Roman", "DejaVu Serif", serif; color: #111; text-align: justify; hyphens: auto; }
h1 { font: 700 15.5pt/1.25 Georgia, serif; text-align: center; margin: 0 6mm 2.5mm; }
h1 + p { text-align: center; font-style: italic; font-size: 9.6pt; margin: 0 0 3.5mm; }
h1 + p + p { margin: 0 7mm 4mm; font-size: 9.6pt; border-top: 0.6pt solid #444; border-bottom: 0.6pt solid #444; padding: 2mm 0; }
h2 { font: 700 11pt Georgia, serif; margin: 3.6mm 0 1.2mm; break-after: avoid; }
p { margin: 1.2mm 0; } ol, ul { margin: 1mm 0; padding-left: 6mm; } li { margin: 0.6mm 0; }
sub, sup { font-size: 70%; line-height: 0; }
table { border-collapse: collapse; width: 100%; font-size: 9pt; margin: 2mm 0; }
th, td { border-bottom: 0.5pt solid #999; padding: 1mm 1.5mm; text-align: left; }
th { border-top: 0.8pt solid #222; border-bottom: 0.8pt solid #222; }
code { font: 8.8pt "DejaVu Sans Mono", monospace; }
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
