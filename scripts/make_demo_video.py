"""Render the 2-minute demo video from the live dashboard, detector output and field clips.

    python scripts/make_demo_video.py  ->  docs/demo_video.mp4

Structure (brief: 20 s problem, 70 s solution working, 30 s impact):
  0-20   the place and the problem (field clip if present, else the map)
  20-90  SpeedGap working: detector on Chennai traffic, video speeds, dashboard (map, profile, risk clock, insights)
  90-120 impact: the what-if, how we measure, what's next
"""
import asyncio
import glob
import json
import os
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
W, H, FPS = 1280, 720, 25
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
INK, AMBER, PAPER = (29, 29, 27), (232, 163, 23), (246, 243, 236)


def font(p, s):
    try:
        return ImageFont.truetype(p, s)
    except OSError:
        return ImageFont.load_default()


def caption(frame, text, sub=None):
    """Bottom band caption, drawn once per scene and alpha-blended."""
    img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(img, "RGBA")
    f1, f2 = font(FONTB, 30), font(FONT, 21)
    h = 92 if sub else 66
    d.rectangle([0, H - h, W, H], fill=(29, 29, 27, 225))
    d.rectangle([0, H - h, 10, H], fill=AMBER + (255,))
    d.text((32, H - h + 14), text, font=f1, fill=(255, 255, 255))
    if sub:
        d.text((32, H - h + 56), sub, font=f2, fill=(210, 206, 196))
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


def card(title, lines, dark=True, big=None):
    img = Image.new("RGB", (W, H), INK if dark else PAPER)
    d = ImageDraw.Draw(img)
    fg = (246, 243, 236) if dark else INK
    d.rectangle([80, 90, 80 + 150, 120], fill=AMBER)
    d.text((92, 93), "SPEEDGAP", font=font(FONTB, 20), fill=INK)
    y = 160
    if big:
        d.text((80, y), big, font=font(SERIF, 64), fill=fg)
        y += 100
    d.text((80, y), title, font=font(SERIF, 40), fill=fg)
    y += 76
    for ln in lines:
        d.text((80, y), ln, font=font(FONT, 27), fill=(190, 186, 176) if dark else (90, 90, 85))
        y += 44
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


def fit(img, w=W, h=H, bg=PAPER):
    """Letterbox an image into the frame."""
    ih, iw = img.shape[:2]
    s = min(w / iw, h / ih)
    r = cv2.resize(img, (int(iw * s), int(ih * s)), interpolation=cv2.INTER_AREA)
    out = np.full((h, w, 3), bg[::-1], np.uint8)
    y, x = (h - r.shape[0]) // 2, (w - r.shape[1]) // 2
    out[y:y + r.shape[0], x:x + r.shape[1]] = r
    return out


def pan(tall, secs, y0=0, y1=None):
    """Scroll a tall page screenshot (already W wide) from y0 to y1."""
    y1 = tall.shape[0] - H if y1 is None else y1
    n = int(secs * FPS)
    for i in range(n):
        t = i / max(n - 1, 1)
        t = t * t * (3 - 2 * t)
        y = int(y0 + (y1 - y0) * t)
        yield tall[y:y + H]


def hold(img, secs):
    for _ in range(int(secs * FPS)):
        yield img


def zoom(img, secs, z0=1.0, z1=1.15):
    n = int(secs * FPS)
    for i in range(n):
        z = z0 + (z1 - z0) * i / max(n - 1, 1)
        M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, z)
        yield cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REPLICATE)


def clip_frames(path, secs, start=0):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    step = fps / FPS
    acc, n = 0.0, int(secs * FPS)
    ok, fr = cap.read()
    while ok and n > 0:
        yield fit(fr, bg=(0, 0, 0))
        n -= 1
        acc += step
        while acc >= 1 and ok:
            ok, fr = cap.read()
            acc -= 1


async def grab_states(html, out):
    """Screenshots of dashboard states at the video's size."""
    from playwright.async_api import async_playwright
    exe = next((p for p in ("/usr/bin/google-chrome", "/usr/bin/chromium") if os.path.exists(p)), None)
    os.makedirs(out, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else await p.chromium.launch()
        pg = await b.new_page(viewport={"width": W, "height": H})
        await pg.goto("file://" + html)
        await pg.wait_for_timeout(1500)
        await pg.screenshot(path=f"{out}/full.png", full_page=True)
        pos = await pg.evaluate("""() => Object.fromEntries(['#tabs','#profile','#heat','#insights','.sim'].map(s =>
            [s, document.querySelector(s).getBoundingClientRect().top + window.scrollY]))""")
        json.dump(pos, open(f"{out}/pos.json", "w"))
        tabs = await pg.query_selector_all(".tab")
        await pg.evaluate("window.scrollTo(0, document.querySelector('#tabs').getBoundingClientRect().top + window.scrollY - 60)")
        for i, t in enumerate(tabs):
            await t.click()
            await pg.wait_for_timeout(250)
            await pg.screenshot(path=f"{out}/tab_{i}.png")
        await pg.evaluate("window.scrollTo(0, document.querySelector('.sim').getBoundingClientRect().top + window.scrollY - 120)")
        for j, v in enumerate(range(80, 35, -5)):
            await pg.fill("#cap", str(v))
            await pg.dispatch_event("#cap", "input")
            await pg.wait_for_timeout(80)
            await pg.screenshot(path=f"{out}/cap_{j:02d}.png")
        await pg.check("#nightSig")
        await pg.dispatch_event("#nightSig", "input")
        await pg.wait_for_timeout(150)
        await pg.screenshot(path=f"{out}/cap_final.png")
        await b.close()


def detector_clip(weights, frames_glob, out_mp4, n=120):
    from ultralytics import YOLO
    m = YOLO(weights)
    files = sorted(glob.glob(frames_glob))[:n]
    vw = cv2.VideoWriter(out_mp4, cv2.VideoWriter_fourcc(*"mp4v"), 8, (W, H))
    for f in files:
        r = m.predict(f, imgsz=640, conf=0.3, verbose=False)[0]
        vw.write(fit(r.plot(line_width=2, font_size=14), bg=(0, 0, 0)))
    vw.release()


def main():
    A = json.load(open(os.path.join(ROOT, "data/processed/site_analysis.json")))
    S, segs = A["summary"], A["segments"]
    top = min(segs, key=lambda s: s["rank"])
    sig = S["signals"][0]
    n = top["windows"]["night"]
    tmp = os.path.join(ROOT, "work/video")
    os.makedirs(tmp, exist_ok=True)
    asyncio.run(grab_states(os.path.join(ROOT, "outputs/dashboard.html"), tmp))
    rd = lambda p: cv2.imread(p)
    full = rd(f"{tmp}/full.png")
    sc = W / full.shape[1]
    full = cv2.resize(full, (W, int(full.shape[0] * sc)))
    pos = {k: int(v * sc) for k, v in json.load(open(f"{tmp}/pos.json")).items()}

    weights = os.path.join(ROOT, "models/speedgap_chennai_yolo11n.pt")
    det_mp4 = os.path.join(tmp, "det.mp4")
    frames_glob = os.environ.get("DEMO_FRAMES", os.path.join(ROOT, "work/demo_frames/*.jpg"))
    if os.path.exists(weights) and glob.glob(frames_glob):
        detector_clip(weights, frames_glob, det_mp4)
    field = sorted(glob.glob(os.path.join(ROOT, "outputs/video_*/annotated.mp4")))
    vids = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(ROOT, "outputs/video_*/summary.json")))]

    out = os.path.join(ROOT, "docs/demo_video.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    total = [0]

    def emit(gen, cap=None, sub=None):
        for fr in gen:
            if cap:
                fr = caption(fr, cap, sub)
            ff.stdin.write(fr.tobytes())
            total[0] += 1

    # ---- 0-20 s: the problem
    emit(hold(card("Every school morning, children cross this road.",
                   ["Tambaram Eastern Bypass, SSM Nagar, Chennai.", "3 + 3 lanes, divided. The sign says 40 km/h."],
                   big=None), 4))
    mapimg = fit(rd(os.path.join(ROOT, "docs/img/map.png")))
    if field:
        emit(clip_frames(field[0], 8), "A highway-grade road between homes and a school", "SSM Nagar signal, our field video")
    else:
        emit(zoom(mapimg, 8, 1.0, 1.25), "Homes on one side, the school on the other", "SSM Nagar apartments (south) and the school campus (north)")
    emit(zoom(mapimg, 8, 1.25, 1.35), "A signal came after years. It covers only a few metres.",
         "and at night people drive rash on this stretch")

    # ---- 20-90 s: SpeedGap working
    if os.path.exists(det_mp4):
        emit(clip_frames(det_mp4, 12), "The eyes: YOLO fine-tuned on Chennai traffic",
             "two-wheelers, autos, buses, cars, bicycles and people on foot")
    if vids:
        v = vids[0]
        emit(hold(card(f"Measured at the signal: v85 = {v.get('v85', '-')} km/h",
                       [f"{round(100 * v.get('share_over_posted', 0))}% of vehicles above the 40 km/h sign",
                        f"{v.get('crossings_per_hour', '-')} pedestrian crossings an hour",
                        f"{v['serious_conflicts']} serious near-misses (PET < 1.5 s) in {v['duration_min']} min"], dark=False), 6))
    emit(pan(full, 6, 0, 0), "SpeedGap: the road, stretch by stretch, hour by hour", "built from a phone video and an OpenStreetMap export")
    tabs = sorted(glob.glob(f"{tmp}/tab_*.png"))
    for i, t in enumerate(tabs):
        emit(hold(rd(t), 2.6), "The risk changes through the day", S["windows"][list(S["windows"])[i]]["label"])
    y_prof = pos["#profile"] - 110
    emit(pan(full, 5, pos["#tabs"] - 60, y_prof), "Black: traffic speed. Green: what a person survives.",
         "the red gap is where the road is faster than people can take")
    emit(hold(full[y_prof:y_prof + H], 5), f"The signal sits {abs(top['mid_m'] - sig['chainage']):.0f} m off the desire line",
         f"crossing demand peaks at {top['start_m']:.0f}-{top['end_m']:.0f} m, where the apartments face the school")
    y_heat = pos["#heat"] - 120
    emit(pan(full, 4, y_prof, y_heat), "The risk clock: every 50 m, every time window")
    emit(hold(full[y_heat:y_heat + H], 6), f"At night: {n['v']} km/h where people survive {n['v_safe']}",
         f"a pedestrian hit at {n['v']} has ~{round(100 / (1 + np.exp(6.9 - 0.09 * n['v'])))}% chance of dying; at 30, 1.5%")
    y_ins = pos["#insights"] - 90
    emit(pan(full, 4, y_heat, y_ins), "What we found")
    emit(hold(full[y_ins:y_ins + H], 6), "Insights written from the data, not by hand")

    # ---- 90-120 s: impact
    caps = sorted(glob.glob(f"{tmp}/cap_*.png"))
    for c in caps[:-1]:
        emit(hold(rd(c), 0.7), "Test a fix before building it", "cap the top stretch: raised crossing, rumble strips, enforcement")
    emit(hold(rd(caps[-1]), 5), "40 km/h on the top stretch + a signal that holds at night",
         "about three quarters less pedestrian death risk across the day (model)")
    emit(hold(card("How we'll know it worked",
                   ["Same camera, same hours: v85, share over 40,", "crossings outside the signal, near-misses per 100 crossings.",
                    "", "Next: the whole bypass by GPS drive, a night model,",
                    "and a pilot with the Chengalpattu Road Safety Committee."]), 9))
    emit(hold(card("SpeedGap", ["Finds where a road invites a speed its people can't survive, and when.",
                                "Runs on a phone, OpenStreetMap and UDISE+. Any road, any city."],
                   big=None), 5))
    ff.stdin.close()
    ff.wait()
    print(out, round(total[0] / FPS, 1), "s")


if __name__ == "__main__":
    main()
