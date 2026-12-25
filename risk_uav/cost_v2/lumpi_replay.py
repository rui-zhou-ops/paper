"""Side-by-side, native time scale. A separate close reading shows one complete traversal."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path
import subprocess
from PIL import Image, ImageDraw, ImageFont
from lumpi_project import B, W, H, VIDEO, cv2, pd, np, timebase, sealed
from lumpi_road import pix, MW, MH
import lumpi_road

BG = (29, 21, 12)
INK = (250, 248, 241)
SOFT = (202, 185, 159)
MINT = (195, 240, 36)
GOLD = (45, 175, 255)
AA = cv2.LINE_AA
MX, MY = 1056, 100
VW, VH = 1025, 770
WIDTH, HEIGHT = 1920, 968


def caption(im, *items):
    a = Image.fromarray(im)
    d = ImageDraw.Draw(a)
    for x, y, s, size, col, bold in items:
        face = ImageFont.truetype("msyhbd.ttc" if bold else "msyh.ttc", size)
        d.text((x, y), s, font=face, fill=col)
    im[:] = np.asarray(a)


def number(im, x, y, s, size=0.52, col=INK):
    for c, w in [(BG, 4), (col, 1)]:
        cv2.putText(im, str(s), (x, y), cv2.FONT_HERSHEY_DUPLEX, size, c, w, AA)


def symbol(im, x, y, mode):
    if mode == "ref":
        cv2.circle(im, (x, y), 7, BG, 4, AA)
        cv2.circle(im, (x, y), 7, INK, 2, AA)
    elif mode == "base":
        cv2.drawMarker(im, (x, y), BG, cv2.MARKER_TILTED_CROSS, 12, 5, AA)
        cv2.drawMarker(im, (x, y), GOLD, cv2.MARKER_TILTED_CROSS, 12, 2, AA)
    else:
        cv2.circle(im, (x, y), 5, BG, -1, AA)
        cv2.circle(im, (x, y), 4, MINT, -1, AA)


def layout(focus):
    canvas = np.full((HEIGHT, WIDTH, 3), BG, np.uint8)
    canvas[MY : MY + MH, MX : MX + MW] = cv2.imread(
        str(B / ("detail.png" if focus else "wide.png"))
    )
    caption(
        canvas,
        (
            24,
            10,
            "汉诺威路口     |     " + ("单车穿越复盘" if focus else "固定机位轨迹复现"),
            33,
            INK,
            True,
        ),
        (
            25,
            60,
            "LUMPI    /    Measurement 4    •    Camera 6                    原画叠加跟踪编号",
            20,
            SOFT,
            False,
        ),
        (MX, 11, "道路俯视图", 31, INK, True),
        (MX, 60, "相机画面反投影与道路矢量线", 20, SOFT, False),
        (1404, 57, "框底落地", 21, GOLD, True),
        (1565, 57, "中心 0.8 m", 21, MINT, True),
        (1741, 57, "三维标注", 21, INK, True),
        (23, 883, "时间", 22, SOFT, False),
        (385, 883, "编号" if focus else "画面跟踪数", 22, SOFT, False),
        (643, 883, "已匹配帧" if focus else "本帧配对", 22, SOFT, False),
        (MX, 883, "单车偏差" if focus else "本帧中位偏差", 22, SOFT, False),
        (
            24,
            933,
            "LUMPI  ·  Busch, Koetsier & Axmann (2022)   /   doi.org/10.25835/z54qcu1b   /   CC BY-NC 3.0",
            16,
            SOFT,
            False,
        ),
        (
            MX,
            930,
            "仅画有观测的轨迹，缺帧断开。"
            + (
                "单车回放保留整段轨迹。"
                if focus
                else "尾迹显示最近 3 秒。未配对不计入偏差。"
            ),
            17,
            SOFT,
            False,
        ),
    )
    for x, k in [(1385, "base"), (1547, "alt"), (1721, "ref")]:
        symbol(canvas, x, 74, k)
    x, y = MX + 25, MY + MH - 28
    cv2.line(canvas, (x, y), (x + round(10 * lumpi_road.SCALE), y), INK, 3, AA)
    number(canvas, x, y - 10, "10 m", 0.55)
    return canvas


def at(t):
    return f"{t//600:02d}:{(t//10)%60:02d}.{t%10}"


def project(df, a, b):
    good = (
        np.isfinite(df[a])
        & np.isfinite(df[b])
        & (df[a].abs() < 1000)
        & (df[b].abs() < 1000)
    )
    ans = np.full((len(df), 2), -5000, dtype=int)
    ans[good] = pix(df.loc[good, [a, b]].to_numpy())
    return ans


def tables(est, ref):
    xy = project(est, "center_x", "center_y")
    base = project(est, "ground_x", "ground_y")
    gt = project(ref, "gx", "gy")
    box = np.rint(
        est[["x1", "y1", "x2", "y2"]].to_numpy() * np.array([VW / W, VH / H] * 2)
    ).astype(int)
    p = defaultdict(list)
    g = defaultdict(list)
    for f, k, (x, y), (u, v), (x1, y1, x2, y2) in zip(
        est.frame, est.net_id, xy, base, box
    ):
        p[f].append(
            (
                k,
                (int(x), int(y)),
                (int(u), int(v)),
                (int(x1), int(y1), int(x2), int(y2)),
            )
        )
    for f, key, k, (x, y), e1, e2 in zip(
        ref.frame, ref.gid, ref.net_id, gt, ref.ground_m, ref.center_m
    ):
        g[f].append((key, int(k) if np.isfinite(k) else -1, (int(x), int(y)), e1, e2))
    return p, g


def write_video(args, idx, data, focus=None):
    p, g = data
    highlighted = focus is not None
    if highlighted:
        start, end = int(focus.start), int(focus.end)
        outfile = "crossing.mp4"
    else:
        start, end = 1, len(idx)
        outfile = "intersection.mp4"
    size = f"{WIDTH}x{HEIGHT}"
    fn = args.out / outfile
    fps = 5 if highlighted else 10
    cmd = [
        str(args.ffmpeg),
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        size,
        "-r",
        str(fps),
        "-i",
        "-",
        "-an",
        "-vcodec",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(fn),
    ]
    template = layout(highlighted)
    if highlighted:
        caption(template, (713, 15, "0.5 倍速   /   单车示例", 24, GOLD, True))
    cap = cv2.VideoCapture(str(VIDEO))
    pos = int(idx[start - 1])
    if pos:
        cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
    history = defaultdict(list)
    matched = 0
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as ff:
        for f in range(start, end + 1):
            while pos <= idx[f - 1]:
                assert cap.grab()
                pos += 1
            ok, a = cap.retrieve()
            assert ok
            screen = template.copy()
            left = screen[MY : MY + MH, 24 : 24 + VW]
            right = screen[MY : MY + MH, MX : MX + MW]
            cv2.resize(a, (VW, VH), dst=left, interpolation=cv2.INTER_LINEAR)
            refs = [z for z in g[f] if not highlighted or z[0] == focus.gid]
            preds = [z for z in p[f] if not highlighted or z[0] == focus.net_dominant]
            errors = [
                (z[3], z[4])
                for z in refs
                if np.isfinite(z[3]) and (not highlighted or z[1] == focus.net_dominant)
            ]
            matched += len(errors)

            def trail(key, point, canvas, col, width):
                track = history[key]
                if track and f - track[-1][0] > 1:
                    track.clear()
                track.append((f, point))
                if not highlighted and len(track) > 30:
                    del track[0]
                if len(track) > 1:
                    pts = np.array([t[1] for t in track], np.int32)
                    cv2.polylines(canvas, [pts], False, BG, width + 2, AA)
                    cv2.polylines(canvas, [pts], False, col, width, AA)

            for key, k, pt, _, _ in refs:
                trail(("gt", key), pt, right, INK, 2 if highlighted else 1)
            for k, pt, base, box in preds:
                x, y, u, v = box
                cv2.rectangle(left, (x, y), (u, v), MINT, 3 if highlighted else 1, AA)
                number(
                    left,
                    max(1, x),
                    max(19, y - 5),
                    k,
                    0.65 if highlighted else 0.47,
                    MINT,
                )
                trail(
                    ("img", k),
                    ((x + u) // 2, (y + v) // 2),
                    left,
                    MINT,
                    3 if highlighted else 1,
                )
                if pt[0] != -5000:
                    trail(("est", k), pt, right, MINT, 3 if highlighted else 2)
                if highlighted:
                    trail(("ground", k), base, right, GOLD, 2)
            for key, k, pt, _, _ in refs:
                symbol(right, *pt, "ref")
            for k, pt, base, box in preds:
                symbol(right, *base, "base")
                symbol(right, *pt, "alt")
                if 0 < pt[0] < MW - 20 and 12 < pt[1] < MH:
                    number(
                        right,
                        pt[0] + 8,
                        pt[1] - 5,
                        k,
                        0.54 if highlighted else 0.45,
                        MINT,
                    )
            number(screen, 92, 910, f"{at(f-1)} / {at(len(idx))}", 0.72)
            number(
                screen,
                528,
                910,
                str(int(focus.net_dominant) if highlighted else len(preds)),
                0.8,
                MINT,
            )
            number(
                screen,
                779,
                910,
                (
                    f"{matched} / {end-start+1}"
                    if highlighted
                    else f"{len(errors)} / {len(refs)}"
                ),
                0.8,
            )
            vals = np.median(np.array(errors), axis=0) if errors else [None, None]
            for i, x in enumerate([1290, 1570]):
                symbol(screen, x, 901, "base" if i == 0 else "alt")
                number(
                    screen,
                    x + 20,
                    910,
                    f"{vals[i]:.2f} m" if vals[i] is not None else "--",
                    0.86,
                    GOLD if i == 0 else MINT,
                )
            cv2.line(
                screen,
                (24, 923),
                (24 + int((WIDTH - 48) * (f - start + 1) / (end - start + 1)), 923),
                MINT,
                2,
                AA,
            )
            if (highlighted and f == start + int(0.78 * (end - start))) or (
                not highlighted and f == 110
            ):
                cv2.imwrite(str(fn.with_suffix(".jpg")), screen, [1, 95])
            ff.stdin.write(memoryview(screen))
            if (f - start) % 1000 == 0:
                print(fn.name, f, flush=True)
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError("encoding failed")
    cap.release()
    print(fn, start, end, matched, flush=True)


def main():
    cli = ArgumentParser()
    cli.add_argument("out", type=Path)
    cli.add_argument("ffmpeg", type=Path)
    cli.add_argument("--one", choices=["full", "example"])
    args = cli.parse_args()
    cv2.setNumThreads(1)
    args.out.mkdir(parents=True, exist_ok=True)
    meta, est = sealed()
    ref = pd.read_csv(B / "reference_and_errors.csv")
    cars = pd.read_csv(B / "vehicles.csv")
    cars = cars[cars.crossing].copy()
    cars["share"] = cars.net_hits / cars.frames
    winner = cars.sort_values(
        ["share", "extent", "gid"], ascending=[False, False, True]
    ).iloc[0]
    print(winner.to_dict(), flush=True)
    _, idx = timebase()
    if args.one != "full":
        lumpi_road.configure(True)
        write_video(args, idx, tables(est, ref), winner)
    if args.one != "example":
        lumpi_road.configure(False)
        write_video(args, idx, tables(est, ref))


if __name__ == "__main__":
    main()
