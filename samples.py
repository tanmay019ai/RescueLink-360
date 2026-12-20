"""Original, schematic, non-graphic motion clips. No accuracy claims."""

from pathlib import Path
import cv2 as cv, numpy as np, imageio_ffmpeg as ff

folder = Path("private/fixtures")
folder.mkdir(exist_ok=True, parents=True)
for scenario in [
    "road_accident",
    "vehicle_fire",
    "building_fire",
    "traffic",
    "uncertain",
]:
    w = ff.write_frames(
        str(folder / (scenario + ".mp4")),
        (640, 352),
        fps=10,
        output_params=["-threads", "1"],
    )
    w.send(None)
    for t in range(24):
        a = np.full((352, 640, 3), (167, 209, 230), np.uint8)

        def rect(x, y, b, h, c):
            cv.rectangle(a, (x, y), (x + b, y + h), c, -1)

        rect(0, 214, 640, 138, (55, 65, 78))
        for x in range(0, 640, 90):
            rect(x, 282, 44, 4, (210, 210, 190))
        rect(240, 55, 210, 158, (112, 124, 125))
        for y in [70, 125]:
            for x in range(254, 434, 48):
                rect(x, y, 29, 37, (240, 225, 175))

        def car(x, y, c):
            rect(x, y, 106, 26, c)
            rect(x + 24, y - 22, 57, 22, c)
            rect(x + 30, y - 18, 44, 16, (185, 216, 235))
            for k in [20, 83]:
                cv.circle(a, (x + k, y + 26), 12, (20, 22, 30), -1)

        car(
            min(216, 15 * t)
            if scenario == "road_accident"
            else 220
            if scenario == "vehicle_fire"
            else 15 * t,
            236,
            (40, 110, 187),
        )
        car(
            max(322, 525 - 15 * t) if scenario == "road_accident" else 510 - 16 * t,
            236 if scenario == "road_accident" else 307,
            (197, 62, 40),
        )
        if scenario.endswith("fire"):
            x, y = (293, 235) if scenario == "vehicle_fire" else (362, 153)
            for j in range(10):
                cv.circle(
                    a,
                    (x + j * 6, y - 65 - j * 15 - t % 8),
                    15 + j * 2,
                    (75 + j * 4, 77 + j * 4, 81 + j * 4),
                    -1,
                )
            for k in range(-36, 32, 11):
                cv.fillConvexPoly(
                    a,
                    np.array(
                        [
                            [x + k - 12, y],
                            [x + k, y - 45 - (t * 7 + k) % 47],
                            [x + k + 17, y],
                        ]
                    ),
                    (255, 95 + (t * 15 + k) % 120, 12),
                )
        if scenario == "uncertain":
            a[:] = (99 + t, 106 + t, 117 + t)
        w.send(a.tobytes())
    w.close()
