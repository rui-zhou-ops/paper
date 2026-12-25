"""Orthorectify the fixed view for display only. Overlay LUMPI map polylines."""

from lumpi_project import B, MAP, VIDEO, W, H, camera, road, np, cv2

MW, MH = 840, 770
SCALE = 5.25
K, dist, T, r, t = camera()
fwd = T[:2, 2] / np.linalg.norm(T[:2, 2])
basis = np.array([[fwd[1], -fwd[0]], -fwd])
origin = np.array([MW / 2, 580.0])
# Match the image's left-right orientation in the metric map.
assert np.dot(basis[0], T[:2, 0]) > 0.99


def configure(detail=False):
    global SCALE, origin
    SCALE = 7.8 if detail else 5.25
    origin = np.array([MW / 2, 510.0 if detail else 580.0])


def pix(points):
    return np.rint(np.array(points) @ basis.T * SCALE + origin).astype(np.int32)


def warp_frames():
    m, _ = road()
    yy, xx = np.indices((MH, MW))
    p = (np.c_[xx.ravel(), yy.ravel()] - origin) @ basis / SCALE
    xyz = np.c_[p, p @ m[:2] + m[2]]
    uv = cv2.projectPoints(xyz, r, t, K, dist)[0].reshape(-1, 2)
    uv[(xyz - T[:3, 3]) @ T[:3, 2] < 1] = -1
    return uv.astype("f").reshape(MH, MW, 2)


def draw(a):
    valid = a.max(2) > 0
    a = cv2.addWeighted(a, 0.70, np.full_like(a, [40, 31, 17]), 0.30, 0)
    a[~valid] = [49, 39, 25]
    lay = a.copy()
    for line in MAP.read_text().splitlines():
        p = pix(np.fromstring(line, sep=",").reshape(-1, 2))
        cv2.polylines(lay, [p], False, (222, 223, 211), 1, cv2.LINE_AA)
    bg = cv2.addWeighted(a, 0.57, lay, 0.43, 0)
    return bg


def run(detail=False):
    configure(detail)
    cap = cv2.VideoCapture(str(VIDEO))
    pos = np.linspace(0, int(cap.get(7)) - 5, 49, dtype=int)
    frames = []
    uv = warp_frames()
    for i in pos:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
        ok, frame = cap.read()
        assert ok
        frames.append(cv2.remap(frame, uv, None, cv2.INTER_LINEAR))
    cap.release()
    im = np.partition(np.stack(frames, axis=3), len(frames) // 2, axis=3)[
        :, :, :, len(frames) // 2
    ].copy()
    assert cv2.imwrite(str(B / ("detail.png" if detail else "wide.png")), draw(im))


if __name__ == "__main__":
    run()
    run(True)
