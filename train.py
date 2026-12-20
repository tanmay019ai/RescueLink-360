"""Optional isolated training environment. Never installs or activates a model in the app."""

from pathlib import Path
import argparse

p = argparse.ArgumentParser()
p.add_argument("data", type=Path)
p.add_argument("--device", default="cpu")
p.add_argument("--epochs", type=int, default=30)
if __name__ == "__main__":
    args = p.parse_args()
    from ultralytics import YOLO

    model = YOLO("yolov8n.pt")
    model.train(
        data=str(args.data.resolve()),
        epochs=args.epochs,
        batch=2,
        imgsz=640,
        workers=0,
        device=args.device,
        project="private/training",
    )
    best = YOLO(model.trainer.best)
    print(best.val(split="test", device=args.device, batch=2))
    best.export(format="onnx", opset=12, imgsz=640, simplify=False)
