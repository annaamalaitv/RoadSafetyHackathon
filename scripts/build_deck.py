"""Build the pitch deck (10 slides, 16:9) as a PDF from live results.

    python scripts/build_deck.py   ->  docs/pdf/pitch_deck.pdf
Needs: data/processed/site_analysis.json, docs/img/*.png (scripts/snap_dashboard.py),
optional models/detector_metrics.json and outputs/video_*/summary.json.
"""
import asyncio
import glob
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
IMG = os.path.join(ROOT, "docs", "img")


def pfat(v):
    import math
    return 1 / (1 + math.exp(6.9 - 0.09 * v))


def img(name, style=""):
    p = os.path.join(IMG, name)
    return f'<img src="file://{p}" style="{style}">' if os.path.exists(p) else f'<div class="ph">{name} pending</div>'


CSS = """
@page { size: 1600px 900px; margin: 0 }
* { box-sizing: border-box }
body { margin: 0; font: 31px/1.4 "Segoe UI", system-ui, sans-serif; color: #1d1d1b; }
.s { width: 1600px; height: 900px; padding: 64px 80px; position: relative; background: #f6f3ec; overflow: hidden; page-break-after: always; }
.s.dark { background: #1d1d1b; color: #f6f3ec; }
.tag { font: 800 15px system-ui; letter-spacing: .14em; text-transform: uppercase; background: #e8a317; color: #1d1d1b; padding: 3px 9px; display: inline-block; }
h1 { font: 700 64px/1.08 Georgia, serif; margin: 20px 0 18px; }
h2 { font: 700 56px/1.12 Georgia, serif; margin: 16px 0 24px; }
.big { font: 400 58px/1.15 Georgia, serif; }
em { font-style: normal; background: linear-gradient(transparent 62%, #e8a317 62%); }
.dark em { color: #1d1d1b; background: #e8a317; padding: 0 8px; }
.muted { color: #6b6a64 } .dark .muted { color: #b7b2a5 }
.cols { display: grid; gap: 40px; }
.c2 { grid-template-columns: 1fr 1fr } .c3 { grid-template-columns: repeat(3, 1fr) } .c12 { grid-template-columns: 1fr 1.25fr } .c21 { grid-template-columns: 1.35fr 1fr }
.box { background: #fffdf8; border: 1px solid #e2dccd; border-radius: 14px; padding: 24px 26px; }
.box b { display: block; font-size: 30px; margin-bottom: 6px; }
.box p { margin: 0; font-size: 26px; color: #444 }
ul { margin: 8px 0; padding-left: 28px } li { margin: 12px 0 }
.n { font: 700 78px/1 Georgia, serif } .nl { font-size: 24px; color: #6b6a64; margin-top: 8px }
.foot { position: absolute; bottom: 26px; left: 80px; right: 80px; font-size: 15px; color: #8a877d; display: flex; justify-content: space-between }
img { max-width: 100%; border-radius: 10px; border: 1px solid #e2dccd; display: block }
.ph { border: 2px dashed #c9c1ae; border-radius: 10px; padding: 60px; text-align: center; color: #8a877d }
table { border-collapse: collapse; width: 100%; font-size: 26px } td, th { border-bottom: 1px solid #e2dccd; padding: 13px 12px; text-align: left } th { color: #6b6a64; font-weight: 600 }
.vs td:first-child { color: #6b6a64; width: 28% }
.step { border-left: 6px solid #e8a317; padding: 4px 0 4px 20px; margin-bottom: 26px }
.step b { font-size: 31px } .step div { font-size: 25px; color: #555 }
"""


def slides(A, DT, V):
    S, segs = A["summary"], A["segments"]
    top = min(segs, key=lambda s: s["rank"])
    sig = S["signals"][0]
    tot = sum(s["demand"] for s in segs) or 1
    cov = sum(s["demand"] for s in segs if s["signal"]) / tot
    n = top["windows"]["night"]
    prov = S["speeds_source"] != "measured"
    speed_note = "provisional speeds until field video is processed" if prov else "speeds measured from our field video"
    foot = lambda k: f'<div class="foot"><span>SpeedGap · Road Safety Hackathon 2027 · Theme: safer speeds on rural roads and highways</span><span>{k}/10</span></div>'
    det = (f"mAP@50 <b>{DT['map50']}</b> on {DT['val_images']} held-out Chennai frames" if DT else "detector metrics pending")
    out = []

    out.append(f"""<div class="s dark"><span class="tag">SpeedGap</span>
<h1 style="font-size:80px;margin-top:60px">The road says <em>{n['v']}</em>.<br>The child crossing it survives <em>{n['v_safe']}</em>.</h1>
<p class="big muted" style="font-size:36px;max-width:1200px">SpeedGap finds where a road invites a speed its people can't survive, and when. It starts with one crossing we know: the Tambaram Eastern Bypass at SSM Nagar.</p>
<p class="muted" style="font-size:26px;position:absolute;bottom:70px">Novelty · Solution · Stage · Impact · Feasibility · Scale · Team · Roadmap</p>{foot(1)}</div>""")

    out.append(f"""<div class="s"><span class="tag">1 · Novelty</span><h2>Everyone catches the violator. We catch the road.</h2>
<table class="vs"><tr><th></th><th>Usual entries</th><th>SpeedGap</th></tr>
<tr><td>Question</td><td>Who broke the rule? Where is the pothole?</td><td><b>Where does the road invite a speed people can't survive?</b></td></tr>
<tr><td>Unit</td><td>one vehicle, one helmet, one crash</td><td>every 50 m of road, and what lives on both sides of it</td></tr>
<tr><td>Time</td><td>one score per spot</td><td>a <b>risk clock</b>: school morning, day, evening, night</td></tr>
<tr><td>When it acts</td><td>after the violation or crash</td><td>before the first death, using homes and schools on each side as the warning</td></tr>
<tr><td>Needs</td><td>cameras on poles, sensors, crash records</td><td>a phone video, an OpenStreetMap export, UDISE+ school list</td></tr></table>
<p style="margin-top:26px">It reads a road the way a planner reads a street edge: <b>homes on one side and a school on the other means people will cross</b>, whatever the drawings say.</p>{foot(2)}</div>""")

    out.append(f"""<div class="s"><span class="tag">The place</span><h2>SSM Nagar: homes on one side, school on the other</h2>
<div class="cols c21"><div>{img('map.png')}</div><div>
<ul><li>Tambaram Eastern Bypass: <b>3 + 3 lanes, divided</b>; the sign says <b>{S['posted_limit']} km/h</b>.</li>
<li>Every school morning children cross from SSM Nagar to the school side.</li>
<li>At night it turns into a race track.</li>
<li>A signal came up at Mahathma Gandhi Road. It fixed a lot, but it took years, and it covers only the few metres around it.</li></ul>
<p class="muted" style="font-size:28px">Chengalpattu district: 3,402 crashes and 936 deaths in 2023, crashes more than doubled since 2021 (TN STA, Road Accident Analysis 2023).</p></div></div>{foot(3)}</div>""")

    out.append(f"""<div class="s"><span class="tag">2 · The solution</span><h2>Phone video + map in, ranked risk clock out</h2>
<div class="cols c2"><div>
<div class="step"><b>1 · Read the land</b><div>Cut the road into 50 m stretches; weigh homes and schools on each side (OSM + UDISE+). Two-sided pull = crossing demand.</div></div>
<div class="step"><b>2 · Set the survivable speed</b><div>Safe System: 30 km/h where people mix, 50 at junctions; school windows tighten it.</div></div>
<div class="step"><b>3 · Measure the real speed</b><div>YOLO fine-tuned on Chennai traffic + ByteTrack + camera calibration: speed per vehicle, crossings, near-misses (PET).</div></div>
<div class="step"><b>4 · Score and test fixes</b><div>Gap × exposure × injury curve for every stretch and hour. Try a fix on the dashboard before building it.</div></div>
</div><div>{img('profile.png')}<p class="muted" style="font-size:22px">Black: traffic speed. Green: survivable. Red fill: the gap. Bars: crossing demand. Night window, {speed_note}.</p>
<p style="font-size:26px"><b>Users:</b> District Road Safety Committee, Tambaram Corporation, Highways Dept., traffic police.</p></div></div>{foot(4)}</div>""")

    vid_rows = "".join(f"<tr><td>{v['window']}</td><td>{v['duration_min']} min</td><td>{v.get('v85','-')}</td><td>{round(100*v.get('share_over_posted',0))}%</td><td>{v.get('crossings_per_hour','-')}</td><td>{v['serious_conflicts']}</td></tr>" for v in V)
    out.append(f"""<div class="s"><span class="tag">3 · Current stage</span><h2>A working proof of concept, not slides</h2>
<div class="cols c12"><div>
<ul style="font-size:26px"><li><b>Site model</b> runs on the real OSM export: {S['n_segments']} stretches over {int(S['road_length_m'])} m.</li>
<li><b>Detector</b>: YOLO11n fine-tuned on the Chennai Traffic Dataset, {det}.</li>
<li><b>Video module</b>: tracking, speed, crossings, near-miss PET. Speed maths unit-tested to under 2% error.</li>
<li><b>GPS drive module</b>: a phone GPX log becomes measured speeds for every stretch.</li>
<li><b>Dashboard</b>: one HTML file, works offline.</li></ul>
{('<table><tr><th>window</th><th>clip</th><th>v85</th><th>over 40</th><th>crossings/h</th><th>near-misses</th></tr>' + vid_rows + '</table>') if V else '<p class="muted">Field video module is built and tested; measured speeds at the SSM Nagar signal are the next step (speeds shown are provisional).</p>'}
</div><div>{img('detections.png')}</div></div>{foot(5)}</div>""")

    out.append(f"""<div class="s"><span class="tag">What it found</span><h2>The signal sits {abs(top['mid_m'] - sig['chainage']):.0f} m off the desire line</h2>
<div class="cols c21"><div>{img('heat.png')}<p class="muted" style="font-size:22px">Risk clock: rows are times of day, columns are 50 m stretches; green line = the signal.</p></div><div>
<div class="n">{round(100*cov)}%</div><div class="nl">of crossing demand sits within the signal's reach</div><br>
<div class="n">{int(top['detour_m'])} m</div><div class="nl">walk to the signal and back from the top stretch ({int(top['start_m'])}-{int(top['end_m'])} m)</div><br>
<div class="n">{round(100*pfat(n['v']))}% → {100*pfat(n['v_safe']):.1f}%</div><div class="nl">death risk if hit at {n['v']} vs {n['v_safe']} km/h (night)</div></div></div>{foot(6)}</div>""")

    out.append(f"""<div class="s"><span class="tag">4 · Road safety impact</span><h2>Target: survivable speed where people actually cross</h2>
<div class="cols c2"><div>{img('sim_fix.png')}<p class="muted" style="font-size:22px">What-if on the dashboard: cap the top stretch at 40 km/h and make the signal hold at night.</p></div><div>
<table><tr><th>We measure</th><th>How</th></tr>
<tr><td>85th-percentile speed, share over 40</td><td>same video tool, before vs after</td></tr>
<tr><td>Near-misses per 100 crossings (PET &lt; 1.5 s)</td><td>same camera spot, same hours</td></tr>
<tr><td>Crossings outside the signal</td><td>tracked pedestrians</td></tr>
<tr><td>Modelled fatality risk</td><td>Rosén &amp; Sander curve, power model</td></tr></table>
<p style="font-size:26px">75 → 40 km/h: a pedestrian's chance of dying if hit goes from ~46% to ~4%. These are model numbers to rank fixes, not a count of lives, and we say so.</p></div></div>{foot(7)}</div>""")

    out.append(f"""<div class="s"><span class="tag">5 · Feasibility and adoption</span><h2>Runs on what a district already has</h2>
<div class="cols c3">
<div class="box"><b>Who deploys</b><p>District Road Safety Committee (Chengalpattu) with Tambaram Corporation and the Highways Department. Police use the ranking to place enforcement.</p></div>
<div class="box"><b>Cost</b><p>A phone, a free OSM export, a laptop. No new hardware on the road. Existing CCTV can be fed in.</p></div>
<div class="box"><b>Pilot</b><p>Tambaram Eastern Bypass, SSM Nagar to Perungalathur: video at the signal and the top stretches, before and after one fix.</p></div></div>
<p style="margin-top:30px">Fixes it points to are cheap too: a raised or signalised crossing where the desire line really is, rumble strips, gateway signs, and a signal that holds at night instead of blinking.</p>{foot(8)}</div>""")

    out.append(f"""<div class="s"><span class="tag">6 · Scalability</span><h2>Any road on OpenStreetMap, any city with phones</h2>
<div class="cols c2"><div><ul>
<li>Change the config: road name + OSM export. The site model reruns in seconds.</li>
<li>Next: the other new bypasses and outer ring roads in Chengalpattu, where homes and schools are filling the land next to them.</li>
<li>Then state highways: in Tamil Nadu they carry 34.5% of road deaths (TN STA 2023).</li>
<li>The detector already knows Indian traffic: autos, two-wheelers, buses.</li></ul></div>
<div class="box"><b>What scales and what doesn't</b><p>The map and school layers scale to a whole district. Speed needs video or a GPS drive per corridor, but a single afternoon drive covers tens of km. Crash records aren't needed to rank, but they make validation stronger.</p></div></div>{foot(9)}</div>""")

    out.append(f"""<div class="s"><span class="tag">7 · Team · 8 · Roadmap</span><h2>Who we are, and what comes next</h2>
<div class="cols c2"><div class="box"><b>Team SpeedGap</b><p><b style="display:inline;font-size:26px">Annaamalai</b>, B.Arch at IIT Kharagpur with a micro-specialisation in AI and Applications. Built the site model, the crossing-demand method, the detector and the dashboard; reads streets as an architect and codes the ML.</p></div>
<div><div class="step"><b>Now</b><div>PoC on the SSM Nagar stretch, field video, provisional → measured speeds.</div></div>
<div class="step"><b>Next 3 months</b><div>Whole bypass by GPS drive and video, night model, pilot with the Chengalpattu Road Safety Committee.</div></div>
<div class="step"><b>Support needed</b><div>Access to iRAD crash points and CCTV feeds; a mentor from CoERS; permission to film at two more crossings.</div></div></div></div>{foot(10)}</div>""")
    return out


async def render(html, pdf):
    from playwright.async_api import async_playwright
    exe = next((p for p in ("/usr/bin/google-chrome", "/usr/bin/chromium") if os.path.exists(p)), None)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1600, "height": 900})
        await pg.goto("file://" + html)
        await pg.wait_for_timeout(500)
        await pg.pdf(path=pdf, width="1600px", height="900px", print_background=True)
        await b.close()


def main():
    A = json.load(open(os.path.join(ROOT, "data/processed/site_analysis.json")))
    mp = os.path.join(ROOT, "models/detector_metrics.json")
    DT = json.load(open(mp)) if os.path.exists(mp) else None
    V = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(ROOT, "outputs/video_*/summary.json")))]
    html = f"<!doctype html><meta charset=utf-8><style>{CSS}</style>" + "".join(slides(A, DT, V))
    os.makedirs(os.path.join(ROOT, "docs/pdf"), exist_ok=True)
    hp = os.path.join(ROOT, "docs/pdf/_deck.html")
    open(hp, "w", encoding="utf-8").write(html)
    pdf = os.path.join(ROOT, "docs/pdf/pitch_deck.pdf")
    asyncio.run(render(hp, pdf))
    os.remove(hp)
    print(pdf)


if __name__ == "__main__":
    main()
