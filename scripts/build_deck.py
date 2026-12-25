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
.tight .step { margin-bottom: 14px } .tight .step b { font-size: 26px } .tight .step div { font-size: 21px }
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
<h1 style="font-size:72px;margin-top:60px">Locating the gap between operating speed and survivable speed on urban-fringe arterials</h1>
<p class="big muted" style="font-size:32px;max-width:1300px">At the highest-ranked segment of the Tambaram Eastern Bypass, the night-time 85th-percentile speed is {n['v']} km/h against a survivable speed of {n['v_safe']} km/h for a crossing pedestrian ({speed_note}).</p>
<p class="muted" style="font-size:26px;position:absolute;bottom:70px">1 Novelty · 2 Solution · 3 Current stage · 4 Impact · 5 Feasibility · 6 Scalability · 7 Team · 8 Roadmap</p>{foot(1)}</div>""")

    out.append(f"""<div class="s"><span class="tag">1 · Novelty</span><h2>The screening variable is the speed–survivability mismatch, resolved by segment and hour</h2>
<table class="vs" style="font-size:23px"><tr><th></th><th>Current practice</th><th>SpeedGap</th></tr>
<tr><td>Variable</td><td>violations, crash counts, road-attribute ratings (iRAP)</td><td><b>V<sub>85</sub> − V<sub>s</sub>, weighted by pedestrian exposure</b></td></tr>
<tr><td>Spatial unit</td><td>junction or blackspot</td><td>50 m segment with the land use on both sides</td></tr>
<tr><td>Temporal unit</td><td>annual aggregate</td><td>five windows: school AM, daytime, school PM, evening, night</td></tr>
<tr><td>Timing</td><td>after crashes accumulate</td><td>before fatalities, from bilateral land use</td></tr>
<tr><td>Inputs</td><td>fixed cameras, sensors, crash records</td><td>phone video or GPS, OSM export, UDISE+ register</td></tr></table>
<p style="margin-top:16px;font-size:23px">Crossing demand is defined as D = √(W<sub>L</sub>·W<sub>R</sub>), the geometric mean of distance-decayed dwelling and school weights on the two sides; it is zero unless both an origin and a destination exist.</p>{foot(2)}</div>""")

    out.append(f"""<div class="s"><span class="tag">Study site</span><h2>Tambaram Eastern Bypass at Mahathma Gandhi Road, SSM Nagar</h2>
<div class="cols c21"><div>{img('map.png')}</div><div>
<table><tr><th>Attribute</th><th>Value</th></tr>
<tr><td>Cross-section</td><td>3 + 3 lanes, divided</td></tr>
<tr><td>Posted limit</td><td>{S['posted_limit']} km/h</td></tr>
<tr><td>Land use</td><td>SSM Nagar apartments on one side; school and college campus on the other</td></tr>
<tr><td>Peak exposure</td><td>07:30–09:00, 15:30–17:00 (school days)</td></tr>
<tr><td>Control</td><td>one signal at {int(sig['chainage'])} m, installed after years of complaints</td></tr></table>
<p class="muted" style="font-size:24px">Chengalpattu district, 2023: 3,402 crashes, 936 deaths; crashes +110.8% over 2021 (TN STA, 2024).</p></div></div>{foot(3)}</div>""")

    out.append(f"""<div class="s"><span class="tag">2 · Solution</span><h2>Segment risk R = Σ<sub>t</sub> h<sub>t</sub>·E<sub>t</sub>·[P(V<sub>85,t</sub>) − P(V<sub>s</sub>)]</h2>
<div class="cols c2 tight"><div>
<div class="step"><b>Exposure</b><div>50 m segments from the OSM centreline; dwelling and school weights within 300 m, decayed by exp(−d/150 m), give D per segment.</div></div>
<div class="step"><b>Survivable speed V<sub>s</sub></b><div>Safe System thresholds (ITF, 2016): 30 km/h where pedestrians mix, 50 at junctions, 70 with occasional crossing, 100 otherwise.</div></div>
<div class="step"><b>Operating speed V<sub>85</sub></b><div>YOLO11n fine-tuned on Chennai traffic, ByteTrack, homography to metres, Theil–Sen speed per track; PET for conflicts.</div></div>
<div class="step"><b>Injury model</b><div>P(v) = 1/(1 + e<sup>6.9−0.090v</sup>) (Rosén and Sander, 2009); counterfactuals recompute R before construction.</div></div>
</div><div>{img('profile.png')}<p class="muted" style="font-size:22px">Night window. Black: V<sub>85</sub>. Green: V<sub>s</sub>. Red: gap. Bars: crossing demand. {speed_note.capitalize()}.</p>
<p style="font-size:24px">Users: District Road Safety Committee, Tambaram City Corporation, State Highways Department, traffic police.</p></div></div>{foot(4)}</div>""")

    vid_rows = "".join(f"<tr><td>{v['window']}</td><td>{v['duration_min']} min</td><td>{v.get('v85','-')}</td><td>{round(100*v.get('share_over_posted',0))}%</td><td>{v.get('crossings_per_hour','-')}</td><td>{v['serious_conflicts']}</td></tr>" for v in V)
    out.append(f"""<div class="s"><span class="tag">3 · Current stage</span><h2>All modules of the proof of concept run on real site data and are tested</h2>
<div class="cols c12"><div>
<table style="font-size:20px"><tr><th>Module</th><th>Status</th></tr>
<tr><td>Site model</td><td>{S['n_segments']} segments over {int(S['road_length_m'])} m from the OSM export</td></tr>
<tr><td>Detector</td><td>YOLO11n, Chennai Traffic Dataset; {det}</td></tr>
<tr><td>Video module</td><td>tracking, speed, crossings, PET; speed error &lt; 2% on synthetic tracks</td></tr>
<tr><td>GPS module</td><td>floating-car V<sub>85</sub> per segment from a GPX log</td></tr>
<tr><td>Dashboard, tests</td><td>single offline HTML file; 7 known-answer tests pass</td></tr></table>
{('<table><tr><th>window</th><th>clip</th><th>v85</th><th>over 40</th><th>crossings/h</th><th>PET &lt; 1.5 s</th></tr>' + vid_rows + '</table>') if V else '<p class="muted" style="font-size:19px">Field video at the SSM Nagar signal is pending; operating speeds are provisional and labelled as such.</p>'}
</div><div>{img('detections.png')}</div></div>{foot(5)}</div>""")

    out.append(f"""<div class="s"><span class="tag">Findings</span><h2>Peak risk lies {abs(top['mid_m'] - sig['chainage']):.0f} m from the signal; {round(100*cov)}% of demand is within its reach</h2>
<div class="cols c21"><div>{img('heat.png')}<p class="muted" style="font-size:22px">Risk matrix: rows are time windows, columns are 50 m segments; green line marks the signal.</p></div><div>
<div class="n">{round(100*cov)}%</div><div class="nl">of crossing demand within 75 m of the signal</div><br>
<div class="n">{int(top['detour_m'])} m</div><div class="nl">added walk via the signal from segment {int(top['start_m'])}–{int(top['end_m'])} m</div><br>
<div class="n">{round(100*pfat(n['v']))}% vs {100*pfat(n['v_safe']):.1f}%</div><div class="nl">P(fatal) at {n['v']} and {n['v_safe']} km/h impact speed</div></div></div>{foot(6)}</div>""")

    out.append(f"""<div class="s"><span class="tag">4 · Road safety impact</span><h2>A 40 km/h cap with night-time signal compliance reduces modelled daily risk by 74%</h2>
<div class="cols c2"><div>{img('sim_fix.png')}<p class="muted" style="font-size:22px">Counterfactual on segments with risk index ≥ 40 (500–1,050 m).</p></div><div>
<table style="font-size:21px"><tr><th>Indicator</th><th>Instrument</th></tr>
<tr><td>V<sub>85</sub>; share above 40 km/h</td><td>video module, before and after</td></tr>
<tr><td>Serious conflicts (PET &lt; 1.5 s) per 100 crossings</td><td>same position and hours</td></tr>
<tr><td>Crossings outside protected phase</td><td>pedestrian tracks</td></tr>
<tr><td>Modelled fatality risk</td><td>Rosén and Sander curve; power model (Nilsson, 2004)</td></tr></table>
<p style="font-size:21px">Reducing impact speed from 75 to 40 km/h lowers P(fatal) from 0.46 to 0.04. These are model estimates for ranking countermeasures, not casualty forecasts.</p></div></div>{foot(7)}</div>""")

    out.append(f"""<div class="s"><span class="tag">5 · Feasibility and adoption</span><h2>Deployment requires a smartphone, a laptop and open data</h2>
<div class="cols c3">
<div class="box"><b>Deployers</b><p>Chengalpattu District Road Safety Committee, Tambaram City Corporation, State Highways Department; traffic police for siting enforcement.</p></div>
<div class="box"><b>Cost</b><p>Software and data are free. No roadside hardware is installed; existing CCTV feeds are accepted. A 15-min clip is processed in about 12 min on CPU.</p></div>
<div class="box"><b>Pilot</b><p>SSM Nagar to Perungalathur: video at the signal and the top-ranked segments, before and after one countermeasure.</p></div></div>
<p style="margin-top:30px">Indicated countermeasures are low-cost: a raised or signalised crossing on the demand peak, rumble strips, gateway signage, and a signal phase that operates at night.</p>{foot(8)}</div>""")

    out.append(f"""<div class="s"><span class="tag">6 · Scalability</span><h2>The method transfers to any corridor mapped in OpenStreetMap</h2>
<div class="cols c2"><div><table>
<tr><th>Step</th><th>Scope</th></tr>
<tr><td>Configuration</td><td>road name and OSM export; site model reruns in seconds</td></tr>
<tr><td>Phase 2</td><td>other bypasses and outer ring roads in Chengalpattu district</td></tr>
<tr><td>Phase 3</td><td>state highways, which carry 34.5% of road deaths in Tamil Nadu (TN STA, 2024)</td></tr>
<tr><td>Detector</td><td>already trained on Indian classes: auto-rickshaw, two-wheeler, bus</td></tr></table></div>
<div class="box"><b>Constraints</b><p>Land-use layers scale to a district at no cost. Operating speed requires video or a GPS drive per corridor; one drive covers tens of kilometres. Crash records are not required for ranking but are required for validation.</p></div></div>{foot(9)}</div>""")

    out.append(f"""<div class="s"><span class="tag">7 · Team · 8 · Roadmap</span><h2>Team and roadmap</h2>
<div class="cols c2"><div class="box"><b>Team SpeedGap</b><p><b style="display:inline;font-size:26px">Annaamalai</b>, B.Arch, IIT Kharagpur; micro-specialisation in AI and Applications. Developed the crossing-demand formulation, the site model, the detector, the video and GPS modules and the dashboard.</p></div>
<div><div class="step"><b>Current</b><div>Proof of concept on the SSM Nagar segment; field video to replace provisional speeds.</div></div>
<div class="step"><b>Next 3 months</b><div>Full bypass by GPS drive and video, night-time detector validation, pilot with the District Road Safety Committee.</div></div>
<div class="step"><b>Support required</b><div>Access to iRAD crash locations and CCTV feeds; a CoERS mentor; permission to record at two further crossings.</div></div></div></div>{foot(10)}</div>""")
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
    pdf = os.path.join(ROOT, "docs/pdf/pitch_deck_web.pdf")
    asyncio.run(render(hp, pdf))
    os.remove(hp)
    print(pdf)


if __name__ == "__main__":
    main()
