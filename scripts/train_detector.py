"""Fine-tune YOLO11n on the Chennai Traffic Dataset (Zenodo 21545806).

    python scripts/train_detector.py --images train/train --labels train_labels/train --epochs 30

Frames come from continuous drives (oncampus_*, offcampus_*), so a random split would put
near-identical frames in train and val. We split by time instead: the last 15% of each
sequence is held out. Writes models/speedgap_chennai_yolo11n.pt and models/detector_metrics.json.
"""
import argparse
import glob
import json
import os
import shutil

NAMES = ["bicycle", "two_wheeler", "car", "bus", "pedestrian", "auto_rickshaw"]


def split(images, labels, out, val_frac=0.15):
    groups = {}
    for p in sorted(glob.glob(os.path.join(images, "*.jpg"))):
        groups.setdefault(os.path.basename(p).split("_frame")[0], []).append(p)
    n = {"train": 0, "val": 0}
    for s in n:
        os.makedirs(f"{out}/images/{s}", exist_ok=True)
        os.makedirs(f"{out}/labels/{s}", exist_ok=True)
    for ps in groups.values():
        cut = int(len(ps) * (1 - val_frac))
        for i, p in enumerate(ps):
            b = os.path.basename(p)[:-4]
            lab = os.path.join(labels, b + ".txt")
            if not os.path.exists(lab):
                continue
            s = "train" if i < cut else "val"
            shutil.copy(p, f"{out}/images/{s}/{b}.jpg")
            shutil.copy(lab, f"{out}/labels/{s}/{b}.txt")
            n[s] += 1
    yaml_path = os.path.join(out, "chennai.yaml")
    with open(yaml_path, "w") as f:
        f.write(f"path: {os.path.abspath(out)}\ntrain: images/train\nval: images/val\nnames:\n")
        f.writelines(f"  {i}: {nm}\n" for i, nm in enumerate(NAMES))
    return yaml_path, n


def export_metrics(weights, data_yaml, n, out="models/detector_metrics.json"):
    from ultralytics import YOLO
    m = YOLO(weights)
    r = m.val(data=data_yaml, imgsz=640, batch=8, device="cpu", plots=False, verbose=False)
    per = []
    for i, nm in enumerate(NAMES):
        per.append({"name": nm, "ap50": round(float(r.box.ap50[i]), 3) if i < len(r.box.ap50) else None,
                    "ap50_95": round(float(r.box.ap[i]), 3) if i < len(r.box.ap) else None})
    met = {"model": "YOLO11n fine-tuned", "train_images": n["train"], "val_images": n["val"],
           "map50": round(float(r.box.map50), 3), "map50_95": round(float(r.box.map), 3),
           "precision": round(float(r.box.mp), 3), "recall": round(float(r.box.mr), 3), "per_class": per}
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(met, open(out, "w"), indent=1)
    return met


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--hours", type=float, default=None, help="stop after this many hours")
    ap.add_argument("--work", default="work/chennai_ds")
    a = ap.parse_args()
    from ultralytics import YOLO
    data, n = split(a.images, a.labels, a.work)
    model = YOLO("yolo11n.pt")
    model.train(data=data, epochs=a.epochs, imgsz=640, batch=16, patience=8, time=a.hours,
                project="work/runs", name="chennai", exist_ok=True)
    best = "work/runs/chennai/weights/best.pt"
    os.makedirs("models", exist_ok=True)
    shutil.copy(best, "models/speedgap_chennai_yolo11n.pt")
    print(export_metrics("models/speedgap_chennai_yolo11n.pt", data, n))
