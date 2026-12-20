import os

os.environ["OPENCV_IO_MAX_IMAGE_PIXELS"] = "20000000"
import cv2 as cv, numpy as np, onnxruntime as ort, imageio_ffmpeg as ff
from functools import lru_cache
from pathlib import Path
from hashlib import sha256
import subprocess

models = {
    "fire": (
        "tanzfisch/fire-smoke-yolov8n-onnx/resolve/main/fire-smoke-yolov8n.onnx",
        "e0f424ebecedd80ba9be95e06d22a68015098762ceecade0eebfd3029a35f48c",
        ["smoke", "fire"],
    ),
    "coco": (
        "Kalray/yolov8/resolve/main/yolov8n.onnx",
        "65158dad735be799c2466fa15e260c09558080bd530b42a8d0c3d1b419afd8b5",
        ["person", "bicycle", "car", "motorcycle", None, "bus", "train", "truck"],
    ),
}


def verify(name):
    path = Path(name + ".onnx")
    if sha256(path.read_bytes()).hexdigest() != models[name][1]:
        raise ValueError("Model hash mismatch")
    return str(path)


if __name__ == "__main__":
    for name, (url, _, _) in models.items():
        if not Path(name + ".onnx").exists():
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "https://huggingface.co/" + url,
                    "-o",
                    name + ".onnx",
                ],
                check=True,
            )
        verify(name)


@lru_cache
def model(name):
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    providers = [
        p
        for p in [
            "CUDAExecutionProvider",
            "DmlExecutionProvider",
            "CPUExecutionProvider",
        ]
        if p in ort.get_available_providers()
    ]
    return ort.InferenceSession(verify(name), opts, providers=providers)


def detect(frame):
    h, w = frame.shape[:2]
    scale = 640 / max(h, w)
    pad = np.full((640, 640, 3), 114, np.uint8)
    x, y = max(1, int(w * scale)), max(1, int(h * scale))
    pad[:y, :x] = cv.resize(frame, (x, y))
    inp = cv.dnn.blobFromImage(pad, 1 / 255, swapRB=True)
    for name, (_, _, labels) in models.items():
        net = model(name)
        out = net.run(None, {net.get_inputs()[0].name: inp})[0][0].T
        for j, label in enumerate(labels):
            if not label:
                continue
            rows = out[out[:, 4 + j] >= 0.35]
            if not len(rows):
                continue
            boxes = rows[:, :4].copy() / scale
            boxes[:, :2] -= boxes[:, 2:] / 2
            scores = rows[:, 4 + j].tolist()
            for idx in cv.dnn.NMSBoxes(boxes.tolist(), scores, 0.35, 0.45)[:40]:
                a, b, c, d = map(int, boxes[idx])
                box = [max(0, a), max(0, b), min(w - 1, a + c), min(h - 1, b + d)]
                if box[2] > box[0] and box[3] > box[1]:
                    yield label, scores[idx], box


def overlap(a, b):
    area = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    i = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )
    return i / (area(a) + area(b) - i)


from media_limits import MAX_SECONDS


def analyze(path, video, progress=None):
    events = []
    seen = {}
    cap = cv.VideoCapture(path, cv.CAP_FFMPEG) if video else None
    fps = cap.get(cv.CAP_PROP_FPS) if video else 1
    if not 0.5 <= fps <= 120:
        raise ValueError("Unsupported rate")
    total = cap.get(cv.CAP_PROP_FRAME_COUNT) if video else 1
    reported = 0
    stride = max(1, round(fps / 3))
    tracks = {}
    serial = 0
    writer = None
    count = 0
    try:
        while True:
            ok, img = cap.read() if video else (True, cv.imread(path))
            if not ok:
                break
            if img is None or count / fps > MAX_SECONDS:
                raise ValueError("Unreadable or long clip")
            if video:
                height, width = img.shape[:2]
                scale = min(1, 1280 / max(height, width))
                if scale < 1:
                    img = cv.resize(
                        img,
                        (
                            max(2, int(width * scale) // 2 * 2),
                            max(2, int(height * scale) // 2 * 2),
                        ),
                        interpolation=cv.INTER_AREA,
                    )
                if progress and total > 0:
                    pct = min(99, int(count * 100 / total))
                    if pct >= reported + 5:
                        progress(pct)
                        reported = pct
            if count % stride == 0:
                current = {}
                for label, score, box in detect(img):
                    ids = [
                        k
                        for k, (l, _, b) in tracks.items()
                        if l == label and k not in current and overlap(box, b) > 0.25
                    ]
                    if not ids:
                        serial += 1
                    k = (
                        max(ids, key=lambda k: overlap(box, tracks[k][2]))
                        if ids
                        else serial
                    )
                    current[k] = (label, score, box)
                    events.append(
                        dict(
                            seconds=count / fps,
                            label=label,
                            score=score,
                            box=box,
                            track=k,
                        )
                    )
                    seen.setdefault(label, set()).add(count)
                tracks = current
            for k, (label, score, (x, y, r, b)) in tracks.items():
                color = (35, 95, 255) if label in ["smoke", "fire"] else (165, 240, 40)
                cv.rectangle(img, (x, y), (r, b), color, 2)
                cv.putText(
                    img,
                    f"{label} {score:.0%} #{k}",
                    (x, max(18, y - 6)),
                    cv.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    color,
                    2,
                )
            count += 1
            if not video:
                if not cv.imwrite(path + ".jpg", img):
                    raise ValueError()
                break
            if writer is None:
                h, w = img.shape[:2]
                if h * w > 2200000:
                    raise ValueError()
                size = (w // 2 * 2, h // 2 * 2)
                writer = ff.write_frames(
                    path + ".mp4",
                    size,
                    fps=fps,
                    macro_block_size=1,
                    output_params=[
                        "-threads",
                        "2",
                        "-preset",
                        "veryfast",
                        "-movflags",
                        "+faststart",
                    ],
                )
                writer.send(None)
            writer.send(
                cv.cvtColor(img[: size[1], : size[0]], cv.COLOR_BGR2RGB).tobytes()
            )
    finally:
        if writer:
            writer.close()
        if cap:
            cap.release()
    if video and total > 0 and count < total * 0.98:
        raise ValueError("Truncated input")
    if video:
        output = cv.VideoCapture(path + ".mp4", cv.CAP_FFMPEG)
        try:
            if (
                not output.isOpened()
                or not output.read()[0]
                or output.get(7) < count * 0.98
            ):
                raise ValueError("Incomplete annotated output")
        finally:
            output.release()
    if not count or video and not Path(path + ".mp4").stat().st_size:
        raise ValueError()
    return events, ", ".join(
        f"{k} ({len(v)} samples)" for k, v in seen.items()
    ) or "No supported detections"
