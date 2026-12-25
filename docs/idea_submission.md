# SpeedGap
### Finding where a road invites a speed its people can't survive

**Road Safety Hackathon 2027 · Card 01: Idea submission**
Team: SpeedGap · Lead: Annaamalai (B.Arch, IIT Kharagpur, micro-specialisation in AI and Applications)

---

## 1. Theme

**Safer speeds on rural roads and highways.**

Our site is a highway-grade road passing through a place where people live. The Tambaram Eastern Bypass is 3 + 3 lanes, divided and straight, signed at 40 km/h (OpenStreetMap), and it cuts through SSM Nagar in Chengalpattu district. The problem is speed, but who gets hurt is the people on foot.

## 2. Problem definition

New bypasses around our cities are built wide and straight, so drivers take them at highway speed. But the land on both sides is houses, schools and shops, and people still have to cross. Nobody measures *where* and *when* the speed the road invites is higher than the speed a person can survive, so signals, speed humps and enforcement come only after years of complaints, or after a death.

## 3. Road users and place

**Who:** school children crossing to school in the morning, and residents walking across at night.
**Where:** the Tambaram Eastern Bypass at the Mahathma Gandhi Road junction, between the SSM Nagar apartments and the school on the other side (Srimathi Sundaravalli Memorial School, with GKM campus nearby).
**When:** 7:30-9:00 am and 3:30-5:00 pm, when children cross; and after 9 pm, when traffic is free and rash.

Every school morning children cross here. A signal finally came up at the junction and fixed a lot, but only after years, and it covers only the few metres around it.

## 4. Proposed solution

**SpeedGap** is an ML tool that turns a phone video and an OpenStreetMap export into a ranked map of where a road is dangerous, and at what time of day.

1. **Reads the land.** It cuts the road into 50 m stretches and finds homes and schools on each side. Homes on one side and a school on the other means people *will* cross.
2. **Sets the survivable speed.** It uses Safe System thresholds: 30 km/h where people mix with traffic, 50 km/h at junctions. The school windows tighten it to 30.
3. **Measures the real speed.** A YOLO detector fine-tuned on Chennai traffic, plus tracking and camera calibration, measures each vehicle's speed from a roadside phone video. It also counts people crossing and catches near-misses using post-encroachment time.
4. **Scores the gap**, hour by hour. It ranks the stretches, shows the risk on a dashboard, and lets you test a fix (cap the speed, add a crossing, make the signal hold at night) before anyone pours concrete.

## 5. Novelty

- **It asks a different question.** Most tools catch a violator, a pothole or a crash after it happens. SpeedGap asks where the road *itself* is telling drivers the wrong speed, and for whom.
- **Time is built in.** The same 50 m is a different place at 8 am and at 11 pm. SpeedGap scores a "risk clock", not one number per spot.
- **It reads the edges the way a planner does.** Crossing demand comes from what is on each side of the road: homes facing a school. It doesn't wait for crash records to pile up.
- **It runs on things a district already has:** a phone, OpenStreetMap and UDISE+ school locations. No LiDAR, no sensors in the road.

## 6. Road safety impact

**Target:** bring the speed down to survivable on the stretches where people actually cross, starting with the highest-ranked stretch at SSM Nagar.

**How we measure it**
- **Before and after:** the 85th-percentile speed and the share of vehicles over 40 km/h at the treated stretch, measured with the same tool.
- **Near-misses:** serious conflicts (PET under 1.5 s) per hour of crossings, before and after.
- **Modelled lives:** dropping from 75 to 40 km/h cuts a pedestrian's risk of dying if hit from about 46% to 4% (Rosén & Sander, 2009). By the Nilsson power model, that is about 90% fewer fatal crashes. These are model numbers, not counted deaths, and we say so.

## 7. Evidence

- India lost **1,72,890 people** on its roads in 2023, and overspeeding was linked to **68.1%** of those deaths (MoRTH, *Road Accidents in India 2023*).
- Tamil Nadu recorded **67,213 crashes and 18,347 deaths** in 2023. **Chengalpattu district**, where this bypass is, had **3,402 crashes and 936 deaths**. Its crashes have **more than doubled since 2021**, from 1,614 to 3,402 (TN State Transport Authority, *Road Accident Analysis 2023*).
- In Tamil Nadu, **red-light jumping** was the top reason for licence suspensions (28%). A signal only works when it is obeyed, which is why the night picture matters.
- **Site evidence from open data:** within 1.6 km of the junction, OSM shows 188 buildings, most of them SSM Nagar homes on one side of the bypass, and the school campus on the other. That is the crossing demand that puts children on the road every school morning.
- **Proof of concept:** the SpeedGap site model ranks the bypass in 50 m stretches. The highest-risk stretch is 750-800 m along, about 120 m from the signal, and only 26% of crossing demand falls within the signal's reach. The detector, fine-tuned on the Chennai Traffic Dataset, reaches mAP@50 0.69 (pedestrians 0.79) on held-out frames. Traffic speeds are provisional until field video is processed with the included video module.

## 8. Feasibility

**Who deploys it:** the District Road Safety Committee (Chengalpattu), Tambaram City Corporation and the Highways Department. Traffic police can use the ranking to place enforcement.

**Cost:** close to zero to run. It needs a phone video (or any existing CCTV feed), a free OSM export and a laptop. The detector runs at about 55 ms a frame on a laptop CPU, so a 15-minute roadside clip is processed in roughly 12 minutes.

**Pilot:** first the Tambaram Eastern Bypass, then the other new bypasses and outer ring roads in Chengalpattu district, where the land beside them is filling up with homes and schools.

---
*PoC repository, demo video and pitch deck are linked in the README.*
