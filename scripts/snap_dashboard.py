"""Take screenshots of dashboard parts for the deck, README and video.

    python scripts/snap_dashboard.py   ->  docs/img/*.png
"""
import asyncio
import os

from playwright.async_api import async_playwright

PARTS = {"map": "#map", "segcard": "#segcard", "profile": "#profile", "heat": "#heat",
         "insights": "#insights", "sim": ".sim", "hero": ".hero"}


async def main(html="outputs/dashboard.html", out="docs/img"):
    os.makedirs(out, exist_ok=True)
    exe = next((p for p in ("/usr/bin/google-chrome", "/usr/bin/chromium") if os.path.exists(p)), None)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
        await pg.goto("file://" + os.path.abspath(html))
        await pg.wait_for_timeout(1500)
        for name, sel in PARTS.items():
            el = await pg.query_selector(sel)
            await el.screenshot(path=f"{out}/{name}.png")
        # a what-if state for the deck
        await pg.fill("#cap", "40")
        await pg.dispatch_event("#cap", "input")
        await pg.check("#nightSig")
        await pg.dispatch_event("#nightSig", "input")
        await pg.wait_for_timeout(200)
        await (await pg.query_selector(".sim")).screenshot(path=f"{out}/sim_fix.png")
        await pg.screenshot(path=f"{out}/dashboard_full.png", full_page=True)
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
