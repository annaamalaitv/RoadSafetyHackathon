"""Mark road points on the first frame of a clip and save a calibration file.

    python scripts/calibrate.py --video field/ssm_signal_am.mp4 --out configs/calib_ssm_signal.json --segment 13

Click 4 or more points on the road surface (corners of lane dashes, kerb points below poles...).
After each click, type its ground position in metres in the terminal as "X Y":
X runs along the road, Y across it (0 = near kerb). Press q when done.
"""
import argparse
import json

import cv2

ap = argparse.ArgumentParser()
ap.add_argument("--video", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--segment", type=int, required=True, help="SpeedGap segment id this camera covers")
ap.add_argument("--width", type=float, default=10.5, help="carriageway width in metres")
a = ap.parse_args()
ok, frame = cv2.VideoCapture(a.video).read()
img_pts, gnd_pts = [], []


def click(ev, x, y, *_):
    if ev == cv2.EVENT_LBUTTONDOWN:
        cv2.circle(frame, (x, y), 6, (0, 165, 255), -1)
        cv2.imshow("calibrate", frame)
        X, Y = map(float, input(f"ground X Y (m) for pixel ({x},{y}): ").split())
        img_pts.append([x, y])
        gnd_pts.append([X, Y])


cv2.imshow("calibrate", frame)
cv2.setMouseCallback("calibrate", click)
while cv2.waitKey(50) & 0xFF != ord("q"):
    pass
json.dump({"image_points": img_pts, "ground_points": gnd_pts, "carriageway_width_m": a.width,
           "segment_id": a.segment}, open(a.out, "w"), indent=1)
print("saved", a.out)
