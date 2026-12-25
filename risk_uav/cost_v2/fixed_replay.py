"""Local-only replay and pixel-coordinate exports. Do not commit images or point data."""

from pathlib import Path
import argparse
import subprocess
import json
from collections import defaultdict
import cv2
from PIL import Image, ImageDraw, ImageFont
from fixed_eval import (
    read,
    reference,
    decisions,
    roots,
    group_tracks,
    rows,
    load_tracks,
    match_frame,
    np,
    pd,
)
from fixed_pilot import source, DATA, BASE

INK = (40, 33, 20)
CYAN = (206, 237, 52)
ORANGE = (66, 171, 255)
LILAC = (255, 138, 229)
PAPER = (247, 244, 233)


def label(im, xy, text, size, color, bold=False):
    pil = Image.fromarray(im)
    draw = ImageDraw.Draw(pil)
    font = ImageFont.truetype("msyhbd.ttc" if bold else "msyh.ttc", size)
    draw.text(xy, text, font=font, fill=color)
    return np.array(pil)


def header(r, mask):
    name = (
        "René-Lévesque   /   高位远景"
        if r.seq == "fix_rene"
        else "Sherbrooke   /   低位路口"
    )
    W = r.width
    canvas = np.full((710, 2 * W + 72, 3), INK, np.uint8)
    canvas = label(canvas, (24, 14), name, 27, PAPER, True)
    canvas = label(
        canvas,
        (25, 57),
        "01   车辆检测与轨迹编号     ·     灰暗区在官方标注范围外",
        18,
        (196, 188, 168),
    )
    canvas = label(canvas, (W + 48, 18), "02   图像平面轨迹", 25, PAPER, True)
    canvas = label(
        canvas,
        (W + 49, 57),
        "框底边中点  /  与左图同一视角  /  缺失帧不插值",
        18,
        (196, 188, 168),
    )
    for i, (txt, col) in enumerate(
        [("跟踪观测", CYAN), ("未匹配参考框", LILAC), ("自动复接轨迹", ORANGE)]
    ):
        x = 25 + i * 191
        cv2.circle(canvas, (x + 6, 663), 6, col, -1, cv2.LINE_AA)
        canvas = label(canvas, (x + 22, 649), txt, 19, PAPER)
    canvas = label(
        canvas,
        (25, 681),
        "Urban Tracker   ·   Jodoin, Bilodeau & Saunier, WACV 2014     /     本地科研回放",
        14,
        (172, 163, 144),
    )
    canvas = label(
        canvas,
        (W + 48, 650),
        "仅显示像素坐标，轨迹线不代表实际路面距离",
        17,
        (190, 184, 165),
    )
    chart = canvas[94:634, W + 48 : W * 2 + 48]
    chart[mask > 0] = (59, 48, 28)
    for x in range(0, W, 90):
        cv2.line(chart, (x, 0), (x, 539), (63, 54, 38), 1)
    for y in range(0, 540, 90):
        cv2.line(chart, (0, y), (W - 1, y), (63, 54, 38), 1)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(chart, contours, -1, (108, 96, 72), 1, cv2.LINE_AA)
    return canvas


def render(r, net, loc, ffmpeg):
    s = r.seq.removeprefix("fix_")
    start, _, _, w, h = DATA[s]
    W = r.width
    fps = json.loads((BASE / "media.json").read_text())[r.seq]["fps"]
    file = BASE / "front" / r.seq / "sort.txt"
    tracks = group_tracks(rows(file))
    ids = roots(tracks, net)
    obs = load_tracks(file)
    gt = reference(r)
    links = {c.new: c.old for c in net.itertuples()}
    mask = cv2.imdecode(
        np.frombuffer(source(s + "_mask.png").read_bytes(), np.uint8), 0
    )
    mask = cv2.resize(
        (mask >= 128).astype("uint8"), (W, 540), interpolation=cv2.INTER_NEAREST
    )
    base = header(r, mask)
    H, total = base.shape[:2]
    movie = loc / (s + ".mp4")
    cmd = [
        str(ffmpeg),
        "-hide_banner",
        "-loglevel",
        "error",
        "-n",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{total}x{H}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-threads",
        "4",
        "-crf",
        "18",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(movie),
    ]
    out = []
    paths = defaultdict(list)
    counts = 0
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in range(1, r.frames + 1):
            image = cv2.imdecode(
                np.fromfile(BASE / "frames" / r.seq / f"img{f:06d}.jpg", np.uint8), 1
            )
            image[mask == 0] = (image[mask == 0] * 0.52).astype(np.uint8)
            frame = base.copy()
            chart = frame[94:634, W + 48 : 2 * W + 48]
            hit = match_frame(gt.get(f, {}), obs.get(f, {}), iou_threshold=0.5)
            for g, box in gt.get(f, {}).items():
                if g not in hit:
                    x, y, u, v = map(round, box)
                    cv2.rectangle(image, (x, y), (u, v), LILAC, 2, cv2.LINE_AA)
            active = obs.get(f, {})
            for k, (x, y, u, v) in active.items():
                px, py = (x + u) / 2, v
                new = int(k in links and not paths[k])
                counts += new
                out.append(
                    [
                        f,
                        start + f - 1,
                        (f - 1) / fps,
                        k,
                        ids[k],
                        links.get(k, "") if new else "",
                        x * w / W,
                        y * h / 540,
                        u * w / W,
                        v * h / 540,
                        px * w / W,
                        py * h / 540,
                    ]
                )
                point = (round(px), round(py))
                col = ORANGE if k in links else CYAN
                if paths[k] and paths[k][-1][0] == f - 1:
                    cv2.line(
                        base[94:634, W + 48 : 2 * W + 48],
                        paths[k][-1][1],
                        point,
                        (54, 108, 155) if k in links else (122, 110, 63),
                        2,
                        cv2.LINE_AA,
                    )
                paths[k].append((f, point))
                recent = paths[k][-90:]
                for (a, b), (c, d) in zip(recent, recent[1:]):
                    if c == a + 1:
                        cv2.line(chart, b, d, col, 2, cv2.LINE_AA)
                cv2.circle(chart, point, 4, col, -1, cv2.LINE_AA)
                cv2.rectangle(
                    image,
                    (round(x), round(y)),
                    (round(u), round(v)),
                    col,
                    2,
                    cv2.LINE_AA,
                )
                for layer, anchor in [
                    (image, (max(1, min(W - 35, round(x))), max(15, round(y) - 5))),
                    (
                        chart,
                        (min(W - 38, point[0] + 6), min(535, max(14, point[1] - 5))),
                    ),
                ]:
                    cv2.putText(
                        layer,
                        str(ids[k]),
                        anchor,
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.47,
                        INK,
                        3,
                        cv2.LINE_AA,
                    )
                    cv2.putText(
                        layer,
                        str(ids[k]),
                        anchor,
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.47,
                        col,
                        1,
                        cv2.LINE_AA,
                    )
            frame[94:634, 24 : 24 + W] = image
            cv2.putText(
                frame,
                f"{(f-1)/fps:05.2f} s     {f:04d} / {r.frames}",
                (total - 289, 44),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.66,
                PAPER,
                1,
                cv2.LINE_AA,
            )
            cv2.putText(
                frame,
                f"LINKS  {counts}",
                (total - 146, 672),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.67,
                ORANGE,
                2,
                cv2.LINE_AA,
            )
            cv2.line(
                frame,
                (24, 639),
                (24 + round((total - 48) * f / r.frames), 639),
                CYAN,
                2,
            )
            if f in (175, 501, 897):
                cv2.imwrite(
                    str(BASE / f"{s}_{f}.jpg"),
                    cv2.resize(
                        frame, (total // 2, H // 2), interpolation=cv2.INTER_AREA
                    ),
                )
            ff.stdin.write(frame.tobytes())
    finally:
        ff.stdin.close()
        if ff.wait() != 0:
            raise RuntimeError("ffmpeg error")
    if counts != len(net):
        raise ValueError("Lost joins")
    df = pd.DataFrame(
        out,
        columns=[
            "clip_frame_1",
            "source_frame_0",
            "time_s",
            "sort_id",
            "net_id",
            "joined_from_sort_id",
            "x_left",
            "y_top",
            "x_right",
            "y_bottom",
            "x_bottom_mid",
            "y_bottom_mid",
        ],
    )
    assert not df.duplicated(["clip_frame_1", "net_id"]).any()
    df.to_csv(loc / (s + "_tracks.csv"), index=False, mode="x", float_format="%.5f")
    print(s, movie.stat().st_size, len(df), counts, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ffmpeg", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    t, p = read()
    d = decisions(t, p)
    for r in t["roster"].itertuples():
        render(r, d[(d.seq == r.seq) & d.method.eq("net")], args.out, args.ffmpeg)
