from pathlib import Path
from fastapi import HTTPException
import math, shutil

MAX_BYTES = 256 * 1024 * 1024
MAX_SECONDS = 600
MAX_PIXELS = 4096 * 2160


def save_upload(file, stem):
    # UploadFile is spooled by Starlette. Do not read a large video into RAM.
    if file.size is not None and file.size > MAX_BYTES:
        raise HTTPException(413, "File exceeds 256 MiB. Choose a smaller clip.")
    header = file.file.read(12)
    file.file.seek(0)
    if header.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif header.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif header[4:8] == b"ftyp":
        mime = "video/mp4"
    else:
        raise HTTPException(415, "Select an MP4 video, JPEG or PNG photo.")
    path = Path(str(stem) + "." + mime.split("/")[1])
    try:
        with path.open("xb") as dest:
            shutil.copyfileobj(file.file, dest, 1024 * 1024)
        import vision as v

        if mime.startswith("video"):
            cap = v.cv.VideoCapture(str(path), v.cv.CAP_FFMPEG)
            try:
                if not cap.isOpened():
                    raise HTTPException(
                        415, "Cannot open this MP4. Export as H.264 MP4 and retry."
                    )
                fps, frames = cap.get(5), cap.get(7)
                w, h = int(cap.get(3)), int(cap.get(4))
                if not 0.5 <= fps <= 120 or not math.isfinite(frames) or frames <= 0:
                    raise HTTPException(
                        415,
                        "Unreadable video timing. Export as constant-frame-rate H.264 MP4.",
                    )
                if frames / fps > MAX_SECONDS:
                    raise HTTPException(
                        413,
                        f"Video is {frames / fps:.1f} seconds. Trim to 10 minutes or less.",
                    )
                if min(w, h) < 2 or max(w, h) > 4096 or w * h > MAX_PIXELS:
                    raise HTTPException(
                        413,
                        f"Video is {w} × {h}. Use up to 4096 × 2160 or portrait equivalent.",
                    )
                if not cap.read()[0]:
                    raise HTTPException(
                        415, "First frame cannot be decoded. Export as H.264 MP4."
                    )
            finally:
                cap.release()
        elif v.cv.imread(str(path)) is None:
            raise HTTPException(
                415, "Cannot decode photo. Use a JPEG or PNG up to 20 MP."
            )
        return str(path), mime
    except Exception as exc:
        path.unlink(missing_ok=True)
        if isinstance(exc, HTTPException):
            raise
        if isinstance(exc, OSError):
            raise HTTPException(
                507, "Unable to store evidence. Check free disk space."
            ) from exc
        raise HTTPException(
            415, "Media could not be decoded. Use H.264 MP4 or a photo up to 20 MP."
        ) from exc
