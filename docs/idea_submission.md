# SpeedGap: Locating the Gap Between Operating Speed and Survivable Speed on Urban-Fringe Arterials

Road Safety Hackathon 2027, Card 01 (Idea Submission). Team SpeedGap. Annaamalai, B.Arch, Indian Institute of Technology Kharagpur (micro-specialisation in AI and Applications).

**Abstract.** We propose SpeedGap, a screening method that divides a road into 50 m segments and estimates, for each segment and time window, the difference between the 85th-percentile operating speed of traffic and the impact speed a pedestrian can be expected to survive. Pedestrian exposure is inferred from the residential and educational land use on opposite sides of the carriageway, so that high-risk segments are identified before crash records accumulate. Operating speeds are measured from roadside video using an object detector fine-tuned on Chennai traffic. Applied to the Tambaram Eastern Bypass at SSM Nagar, the method ranks the segment 750 to 800 m along the corridor highest, approximately 120 m from the existing signal, and finds that only 26% of the estimated crossing demand lies within the signal's area of influence.

## 1. Theme

Safer speeds on rural roads and highways. The study corridor is a highway-grade arterial (three lanes per direction, central median, posted limit 40 km/h) that passes through a residential area. The controllable variable is vehicle operating speed. The population at risk is pedestrians, principally school children, who cross the corridor.

## 2. Problem definition

Bypasses on the urban fringe of Chennai are built to highway geometry, but they pass between residential and educational land uses, so pedestrians must cross traffic whose operating speed exceeds the speed at which a struck pedestrian is likely to survive. No routine, low-cost method locates the segments and times of day at which this speed gap coincides with pedestrian exposure. Countermeasures are therefore installed reactively, after prolonged complaints or fatalities, and frequently at locations offset from the actual crossing demand.

## 3. Road users and place

The road users at risk are pedestrians, chiefly children walking to school, and residents crossing on foot in the evening and at night. The site is the Tambaram Eastern Bypass at its junction with Mahathma Gandhi Road, Chengalpattu district, Tamil Nadu. The SSM Nagar apartments lie on one side of the corridor; Srimathi Sundaravalli Memorial School and a college campus lie on the other. Exposure peaks between 07:30 and 09:00 and between 15:30 and 17:00 on school days. Operating speeds are highest after 21:00, when traffic is free-flowing. A traffic signal installed at the junction after several years of resident complaints reduced the risk at that point but does not serve crossings made elsewhere along the frontage.

## 4. Proposed solution

The corridor is represented as a centreline derived from OpenStreetMap (OSM) and divided into segments *i* of length 50 m. For each segment the method computes the following quantities.

*Survivable speed* V<sub>s,i</sub> is assigned from Safe System thresholds (ITF, 2016) according to the dominant conflict type: 30 km/h where pedestrians mix with traffic, 50 km/h at junctions with side-impact risk, 70 km/h where crossing activity is occasional, and 100 km/h where no roadside activity exists.

*Crossing demand* D<sub>i</sub> = √(W<sub>L</sub> · W<sub>R</sub>), where W<sub>L</sub> and W<sub>R</sub> are the distance-weighted sums of residential buildings and schools on the left and right of the carriageway, each weighted by exp(−d/150 m). The product is zero when either side is empty, which reflects the condition that crossing requires an origin on one side and a destination on the other.

*Operating speed* V<sub>85,i,t</sub> is the 85th-percentile vehicle speed in time window *t*. It is measured from roadside video: a YOLO11n detector fine-tuned on the Chennai Traffic Dataset detects road users, ByteTrack associates detections across frames, a planar homography maps image coordinates to metres, and each vehicle's speed is the Theil–Sen slope of position against time. A GPS floating-car log provides an alternative measurement.

*Risk* is R<sub>i</sub> = Σ<sub>t</sub> h<sub>t</sub> E<sub>i,t</sub> [P(V<sub>85,i,t</sub>) − P(V<sub>s,i</sub>)], where h<sub>t</sub> is the duration of window *t*, E<sub>i,t</sub> is pedestrian exposure (demand scaled by the share of people on foot in that window), and P(v) = 1 / (1 + e<sup>6.9 − 0.090v</sup>) is the pedestrian fatality probability at impact speed *v* (Rosén and Sander, 2009). Near-misses are quantified by post-encroachment time (PET), the interval between a pedestrian leaving a 2 m × 2 m cell of carriageway and a vehicle entering it.

The output is a ranked list of segments, a segment-by-time risk matrix, and a counterfactual module that recomputes R under a proposed speed cap, an additional signalised crossing, or full signal compliance at night.

## 5. Novelty

Current practice locates speed countermeasures from enforcement data, from blackspot lists built on historical crashes, or from road-attribute ratings such as iRAP star ratings. SpeedGap differs in four respects:

1. its screening variable is the mismatch between operating and survivable speed rather than a violation or a crash count;
2. the mismatch is resolved by time of day, since a segment can be acceptable at 08:00 and hazardous at 23:00;
3. pedestrian exposure is derived from bilateral land use, which permits identification before fatalities occur;
4. the required inputs (a phone camera, an OSM export and the UDISE+ school register) are available to any district at negligible cost.

## 6. Road safety impact

The target outcome is a reduction of V<sub>85</sub> to the survivable speed on the highest-ranked segments during the windows of pedestrian exposure. Impact is measured before and after intervention with the same instrument, using four indicators: V<sub>85</sub> and the share of vehicles exceeding 40 km/h; serious conflicts (PET below 1.5 s) per 100 crossings; the share of crossings made outside a protected signal phase; and modelled fatality risk. A reduction in impact speed from 75 to 40 km/h lowers P from 0.46 to 0.04, and the power model (Nilsson, 2004) predicts approximately 92% fewer fatal crashes at the treated location. These values are model estimates used to rank countermeasures, not predicted casualty counts.

## 7. Evidence

India recorded 1,72,890 road deaths in 2023, of which 68.1% were attributed to overspeeding (MoRTH, 2024). Tamil Nadu recorded 67,213 crashes and 18,347 deaths; Chengalpattu district recorded 3,402 crashes and 936 deaths, a 110.8% increase in crashes over 2021. Red-light violation was the most frequent ground for licence suspension in the state (28%) (TN STA, 2024), which limits the protection a signal provides when compliance is low. Within the 1.6 km × 0.9 km study area, OSM records 188 buildings, concentrated on the side of the corridor opposite the school campus. In the proof of concept, the site model ranks segment 750 to 800 m highest, the detector reaches mAP@50 of 0.689 on 280 held-out frames (0.789 for pedestrians), and the counterfactual of a 40 km/h cap with full night-time signal compliance reduces modelled daily risk by 74%. Operating speeds in the site model are provisional values pending field video, and are labelled as such in all outputs.

## 8. Feasibility

The intended deployers are the Chengalpattu District Road Safety Committee, Tambaram City Corporation and the State Highways Department; traffic police can use the ranking to site enforcement. The software and data are free. Equipment is limited to a smartphone and a laptop, and existing CCTV feeds can substitute for new recordings. The detector processes approximately 18 frames per second on a laptop CPU (55 ms per frame), so a 15-minute roadside clip is analysed in about 12 minutes. The proposed pilot covers the Tambaram Eastern Bypass from SSM Nagar to Perungalathur, with measurements before and after one countermeasure at the highest-ranked segment.

**References.** ITF (2016) *Zero Road Deaths and Serious Injuries*, OECD. MoRTH (2024) *Road Accidents in India 2023*. Nilsson, G. (2004) *Traffic Safety Dimensions and the Power Model*, Lund University. Rosén, E. and Sander, U. (2009) *Accident Analysis and Prevention* 41(3), 536–542. TN STA (2024) *Road Accident Analysis in Tamil Nadu 2023*.
