# Field guide: shooting video SpeedGap can measure

1. **Spot:** a raised point (balcony, terrace or footbridge) looking down at the road at an angle. Keep the phone dead still on a tripod or wedged in place; shake ruins speed.
2. **Frame:** 30-40 m of road, both kerbs and the median, with lane dashes visible. Landscape, 1080p, 30 fps.
3. **Clips:** 15-20 min per time window (school morning 7:30-9:00, night after 21:00). Note the start time and the signal state (normal or blinking).
4. **One tape measurement:** the distance between two fixed things in view (two poles, a lane dash plus its gap).
5. **Calibrate:** `python scripts/calibrate.py --video <clip> --out configs/calib_<spot>.json --segment <id>`, then click 4+ road points and type their positions in metres.
6. **Run:** `python -m speedgap.video.analyse --video <clip> --calib configs/calib_<spot>.json --window school_am --out outputs/video_<spot>_am --render`
7. **GPS drive (optional):** log a GPX at 1 s intervals while driving with the traffic, then run `python -m speedgap.drive --gpx <file>`.

Faces and number plates: keep the camera far enough that people aren't identifiable, and don't publish raw clips. Share the annotated output or stills instead.
