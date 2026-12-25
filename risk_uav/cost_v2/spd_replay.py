"""Render local-only, time-synchronised roadside video and vector road map."""

import argparse, subprocess, shutil
from PIL import Image, ImageDraw, ImageFont
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from spd_project import sealed, read, calib, F, DATA, root, cv2, np, pd

BG = (29, 23, 14)
PANEL = (43, 35, 23)
TEXT = (248, 245, 237)
SUB = (186, 177, 151)
CYAN = (226, 224, 42)
AMBER = (53, 178, 255)
PINK = (217, 118, 255)
GRAY = (113, 107, 86)
AA = cv2.LINE_AA
W, H = 2160, 1116
MW, MH = 792, 946
S = 8.5


@lru_cache(None)
def font(size, bold):
    return ImageFont.truetype("msyhbd.ttc" if bold else "msyh.ttc", size)


def words(im, *items):
    img = Image.fromarray(im)
    d = ImageDraw.Draw(img)
    for x, y, s, size, col, bold in items:
        d.text((x, y), s, font=font(size, bold), fill=col)
    im[:] = np.asarray(img)


def small(im, xy, txt, col=TEXT, scale=0.58):
    cv2.putText(im, str(txt), xy, cv2.FONT_HERSHEY_SIMPLEX, scale, BG, 4, AA)
    cv2.putText(im, str(txt), xy, cv2.FONT_HERSHEY_SIMPLEX, scale, col, 1, AA)


def vectors(a):
    return np.array([np.fromstring(x.strip("()"), sep=",") for x in a])


class Road:
    def __init__(self, r):
        _, _, _, A, b = calib(r)
        self.origin = b[:2]
        f = A[:2, 0] / np.linalg.norm(A[:2, 0])
        self.axes = np.array([[f[1], -f[0]], -f])
        self.base = np.array([MW / 2, MH + 14])
        self.map = self.background()

    def screen(self, xy):
        return np.rint(
            (np.array(xy) - self.origin) @ self.axes.T * S + self.base
        ).astype(np.int32)

    def background(self):
        atlas = read(DATA / "maps/yizhuang09.json")
        canvas = np.full((MH * 2, MW * 2, 3), (42, 40, 23), np.uint8)
        # Fill the junction interior using the inner ends of mapped crossing areas.
        inner = []
        for obj in atlas["CROSSWALK"].values():
            pix = 2 * self.screen(vectors(obj["polygon"]))
            if np.linalg.norm(pix.mean(axis=0) - [MW, MH]) < 2 * S * 31:
                inner.extend(pix)
        if inner:
            cv2.fillConvexPoly(
                canvas, cv2.convexHull(np.array(inner)), (70, 58, 40), AA
            )
        polygons = []
        for r in atlas["LANE"].values():
            if (
                not r["centerline"]
                or np.linalg.norm(vectors(r["centerline"][:1])[0] - self.origin) > 400
            ):
                continue
            left, right = [
                2 * self.screen(vectors(r[a + "_boundary"])) for a in ("left", "right")
            ]
            if len(left) < 2 or len(right) < 2:
                continue
            p = np.vstack([left, right[::-1]])
            if (p.max(0) < 0).any() or (p.min(0) > [2 * MW, 2 * MH]).any():
                continue
            polygons.append((p, left, right, r["is_intersection"], r["lane_type"]))
        for p, l, r, j, k in polygons:
            cv2.fillPoly(
                canvas, [p], (70, 58, 40) if k == "CITY_DRIVING" else (63, 55, 35), AA
            )
        for p, l, r, j, k in polygons:
            if not j:
                cv2.polylines(
                    canvas,
                    [l, r],
                    False,
                    (123, 111, 89) if k == "CITY_DRIVING" else (92, 88, 61),
                    2,
                    AA,
                )
        for r in atlas["CROSSWALK"].values():
            p = 2 * self.screen(vectors(r["polygon"]))
            if (p.max(0) < 0).any() or (p.min(0) > [2 * MW, 2 * MH]).any():
                continue
            cv2.fillPoly(canvas, [p], (117, 110, 88), AA)
            if len(p) == 4:
                if np.linalg.norm(p[0] - p[1]) < np.linalg.norm(p[1] - p[2]):
                    p = np.roll(p, 1, axis=0)
                n = max(3, int(np.linalg.norm(p[1] - p[0]) / 15))
                for t in np.linspace(0.04, 0.96, n):
                    a, b = np.rint(p[[0, 3]] * (1 - t) + p[[1, 2]] * t).astype(int)
                    cv2.line(canvas, a, b, (166, 158, 128), 6, AA)
        canvas = cv2.resize(canvas, (MW, MH), interpolation=cv2.INTER_AREA)
        for m in range(10, 111, 10):
            y = round(self.base[1] - m * S)
            for x in range(0, MW, 18):
                cv2.line(canvas, (x, y), (x + 4, y), (84, 79, 57), 1, AA)
            if m % 20 == 0:
                small(canvas, (9, y - 5), str(m) + " m", SUB, 0.48)
        cv2.line(canvas, (MW - 135, MH - 32), (MW - 50, MH - 32), TEXT, 3, AA)
        for x in (MW - 135, MW - 50):
            cv2.line(canvas, (x, MH - 37), (x, MH - 27), TEXT, 2)
        small(canvas, (MW - 119, MH - 43), "10 m", TEXT, 0.53)
        return canvas


def template(road, n, slow, reference):
    a = np.full((H, W, 3), BG, np.uint8)
    a[110:1056, 1336:2128] = road.map
    a[850:1056, 32:1312] = PANEL
    cv2.rectangle(a, (32, 31), (39, 79), CYAN, -1)
    words(
        a,
        (58, 22, "北京亦庄    /    路侧相机与车辆轨迹", 34, TEXT, True),
        (
            59,
            69,
            f"V2X-Seq SPD     ·     YIZHUANG 09     /     0058     ·     {n} 帧     ·     {('1/'+str(slow)) if slow>1 else '1'} 倍速",
            19,
            SUB,
            False,
        ),
        (1336, 24, "道路俯视图", 31, TEXT, True),
        (
            1337,
            68,
            "官方矢量地图    /    上方为相机前方    /    水平等比例",
            18,
            SUB,
            False,
        ),
        (58, 871, "位置估计", 23, TEXT, True),
        (367, 871, "框底边中点投到地面", 22, TEXT, False),
        (810, 871, "框中心投到距地 0.80 米的平面", 22, TEXT, False),
        (58, 928, "距离参照", 23, TEXT, True),
        (
            367,
            929,
            "官方三维框中心" if reference else "可见点云范围中点，仅第 3 至 6 帧有对应",
            21,
            TEXT,
            False,
        ),
        (
            59,
            991,
            "数字为跟踪编号。两侧同步，超出地图范围的远车只在左侧显示。缺帧不插值。",
            20,
            SUB,
            False,
        ),
        (
            32,
            1071,
            "数据来源    清华大学 AIR 等    /    V2X-Seq  ·  CVPR 2023    /    仅供本地科研复核",
            17,
            SUB,
            False,
        ),
        (1336, 1071, "坐标单位为米，地图未按车辆轨迹调整", 17, SUB, False),
    )
    cv2.circle(a, (340, 888), 8, CYAN, -1, AA)
    cv2.circle(a, (783, 888), 9, AMBER, 3, AA)
    cv2.drawMarker(a, (340, 945), PINK, cv2.MARKER_TILTED_CROSS, 20, 4, AA)
    return a


def render(n, loc, ffmpeg, slow):
    rec, ts, obs = sealed(n)
    loc.mkdir(parents=True, exist_ok=True)
    base = root(n)
    truth = (base / "matches.csv").exists() and (base / "official.csv").exists()
    ref = pd.read_csv(base / ("matches.csv" if truth else "lidar_obs.csv"))
    road = Road(rec[0])
    bg = template(road, n, slow, truth)
    history = defaultdict(list)
    duration = ts[-1] + np.median(np.diff(ts))
    fps = 30
    outpath = loc / "comparison.mp4"
    p = subprocess.Popen(
        [
            str(ffmpeg),
            "-loglevel",
            "error",
            "-n",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            f"{W}x{H}",
            "-framerate",
            str(fps),
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-threads",
            "4",
            "-preset",
            "veryfast",
            "-crf",
            "17",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(outpath),
        ],
        stdin=subprocess.PIPE,
    )
    try:
        for i, r in enumerate(rec):
            f = i + 1
            a = bg.copy()
            im = cv2.imdecode(np.fromfile(F / r["image_path"], np.uint8), 1)
            im = cv2.resize(im, (1280, 720), interpolation=cv2.INTER_AREA)
            m = a[110:1056, 1336:2128]
            view = obs[obs.frame == f]
            onmap = 0
            labels = []
            for z in view.itertuples():
                k = z.net_id
                xy = np.array([[z.ground_x, z.ground_y], [z.center_x, z.center_y]])
                if not np.isfinite(xy).all():
                    continue
                foot, ctr = road.screen(xy)
                visible = 0 <= foot[0] < MW and 0 <= foot[1] < MH
                onmap += int(visible)
                x, y, x2, y2 = np.rint(np.array([z.x1, z.y1, z.x2, z.y2]) / 1.5).astype(
                    int
                )
                col = CYAN if visible else (176, 174, 162)
                cv2.rectangle(im, (x, y), (x2, y2), col, 2 if visible else 1, AA)
                if not visible:
                    continue
                cv2.circle(im, ((x + x2) // 2, y2), 4, CYAN, -1, AA)
                lx = max(1, min(x, 1238))
                ly = max(y, 25)
                cv2.rectangle(im, (lx, ly - 25), (lx + 34, ly - 2), BG, -1)
                small(im, (lx + 4, ly - 6), k, col, 0.64)
                h = history[z.raw_id]
                h.append((f, foot, ctr))
                for (g, u, v), (j, w, b) in zip(h, h[1:]):
                    if g + 1 != j or ts[i] - ts[j - 1] > 3:
                        continue
                    cv2.line(m, v, b, (56, 131, 174), 2, AA)
                    cv2.line(m, u, w, CYAN, 3, AA)
                cv2.line(m, foot, ctr, TEXT, 1, AA)
                cv2.circle(m, ctr, 8, BG, 4, AA)
                cv2.circle(m, ctr, 8, AMBER, 2, AA)
                cv2.circle(m, foot, 6, BG, -1, AA)
                cv2.circle(m, foot, 5, CYAN, -1, AA)
                labels.append((foot, ctr, k))
            for z in ref[ref.frame == f].itertuples():
                point = road.screen(
                    [z.ref_x, z.ref_y] if truth else [z.lidar_x, z.lidar_y]
                )
                cv2.drawMarker(m, point, PINK, cv2.MARKER_TILTED_CROSS, 15, 3, AA)
            used = []
            for pos, ctr, k in labels:
                for dx, dy in (
                    (14, 6),
                    (-34, 5),
                    (10, -16),
                    (13, 29),
                    (-33, -13),
                    (-9, -32),
                    (-10, 40),
                    (22, -23),
                    (36, 5),
                ):
                    x, y = pos + [dx, dy]
                    if (
                        4 < x < MW - 26
                        and 18 < y < MH - 3
                        and all(abs(x - u) > 25 or abs(y - v) > 20 for u, v in used)
                        and all(
                            abs(x + 8 - u) > 19 or abs(y - 6 - v) > 18
                            for a0, b0, _ in labels
                            for u, v in (a0, b0)
                        )
                    ):
                        break
                used.append((x, y))
                if abs(dx) > 34 or abs(dy) > 18:
                    cv2.line(
                        m,
                        pos + (np.array((x + 8, y - 6)) - pos) // 3,
                        (x + 8, y - 6),
                        SUB,
                        1,
                        AA,
                    )
                small(m, (x, y), k, TEXT, 0.69)
            a[110:830, 32:1312] = im
            small(
                a, (930, 57), f"{ts[i]:05.2f} s    /    {f:03d} of {n:03d}", TEXT, 0.75
            )
            small(a, (934, 86), f"FRAME  {10698+f:06d}", SUB, 0.50)
            small(a, (1872, 74), f"IN MAP   {onmap:02d} / {len(view):02d}", CYAN, 0.62)
            cv2.line(a, (32, 836), (32 + round(1279 * f / n), 836), CYAN, 3)
            if f in (5, round(0.76 * n), n):
                cv2.imwrite(
                    str(loc / f"frame_{f}.jpg"), a, [cv2.IMWRITE_JPEG_QUALITY, 96]
                )
                cv2.imwrite(
                    str(base / f"sample{f}.jpg"),
                    cv2.resize(a, (1080, 558), interpolation=cv2.INTER_AREA),
                )
            count = round((ts[i + 1] if f < n else duration) * slow * fps) - round(
                ts[i] * slow * fps
            )
            assert count >= 1
            data = a.tobytes()
            for _ in range(count):
                p.stdin.write(data)
    finally:
        p.stdin.close()
        if p.wait() != 0:
            raise RuntimeError("FFmpeg failed to encode the replay")
    shutil.copyfile(base / "pixels_world.csv", loc / "tracks.csv")
    print(n, round(duration * fps * slow), "video frames", outpath)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("n", type=int)
    cli.add_argument("out", type=Path)
    cli.add_argument("ffmpeg", type=Path)
    cli.add_argument("--slow", type=int, default=1)
    a = cli.parse_args()
    render(a.n, a.out, a.ffmpeg, a.slow)
