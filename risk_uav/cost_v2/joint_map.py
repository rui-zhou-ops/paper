"""Manually read corridors on six label-free reference frames. Coordinates in pixels."""

from joint_camera import ANCHORS, record
from road_rules import Camera, geometry, cross, inside, segment, np, pd

# Directed corridor axis with start/end half widths. Leave glare and junction centre unmarked.
FLOW = {
    146: [(439, 187, 403, 536, 56, 59), (585, 533, 610, 188, 67, 63)],
    292: [
        (454, 10, 454, 154, 62, 62),
        (608, 149, 600, 3, 66, 67),
        (450, 330, 440, 535, 65, 68),
        (601, 533, 604, 326, 61, 60),
    ],
    437: [
        (288, 283, 4, 266, 51, 58),
        (4, 426, 257, 451, 49, 50),
        (1004, 364, 460, 312, 60, 54),
        (445, 465, 794, 499, 50, 51),
    ],
    142: [
        (338, 286, 4, 366, 30, 31),
        (5, 464, 409, 374, 64, 50),
        (1008, 178, 850, 194, 48, 36),
        (873, 288, 1019, 272, 50, 50),
    ],
    285: [
        (330, 286, 4, 367, 29, 31),
        (5, 464, 403, 380, 62, 52),
        (1009, 176, 849, 193, 46, 34),
        (859, 288, 1019, 270, 48, 48),
    ],
    427: [
        (313, 296, 4, 370, 28, 31),
        (6, 468, 383, 385, 61, 52),
        (1008, 175, 828, 195, 49, 34),
        (850, 292, 1019, 271, 48, 48),
    ],
}
# Visible channel boundaries and separators, including toll islands.
LINES = {
    146: [
        (414, 193, 375, 530, 67),
        (455, 194, 419, 531, 69),
        (500, 201, 466, 531, 63),
        (590, 191, 564, 533, 68),
        (632, 195, 613, 534, 64),
        (681, 197, 661, 534, 68),
    ],
    292: [
        (421, 4, 415, 154, 58),
        (460, 4, 454, 155, 58),
        (498, 4, 494, 155, 58),
        (573, 5, 577, 152, 58),
        (614, 5, 619, 152, 58),
        (653, 6, 660, 154, 58),
        (411, 334, 403, 533, 61),
        (451, 333, 445, 532, 61),
        (493, 333, 489, 533, 61),
        (584, 327, 581, 530, 64),
        (630, 327, 630, 530, 64),
        (675, 328, 682, 530, 64),
    ],
    437: [
        (4, 217, 282, 234, 62),
        (4, 255, 284, 272, 62),
        (5, 294, 284, 311, 62),
        (2, 374, 266, 400, 55),
        (2, 414, 266, 438, 55),
        (3, 454, 266, 475, 55),
        (448, 254, 981, 310, 55),
        (444, 291, 983, 346, 56),
        (445, 333, 984, 390, 56),
        (441, 409, 994, 459, 68),
        (439, 453, 988, 510, 68),
        (432, 496, 805, 535, 68),
    ],
    142: [],
    285: [],
    427: [],
}
DIV = {
    146: [(535, 189, 516, 533, 140)],
    292: [(533, 4, 535, 143, 145), (538, 328, 534, 533, 145)],
    437: [(4, 332, 279, 349, 126), (445, 372, 1010, 424, 142)],
    142: [(3, 399, 347, 319, 135), (869, 238, 1019, 220, 105)],
    285: [(2, 399, 337, 321, 135), (854, 239, 1019, 221, 105)],
    427: [(1, 401, 321, 325, 135), (841, 239, 1019, 222, 105)],
}
# Persistent kerbside row. We cannot certify individual parking spaces.
PARK = {
    142: [(0, 272), (248, 218), (254, 255), (0, 315)],
    285: [(0, 268), (235, 220), (243, 257), (0, 312)],
    427: [(0, 274), (225, 223), (229, 261), (0, 314)],
}


def cues(t, item):
    if item is None:
        return [False] * 9 + [0]
    a, b, scale, slow = item
    zone = t in PARK and inside(a, PARK[t]) and inside(b, PARK[t])
    dist = np.linalg.norm(a - b) / scale
    parking = (
        (1 if dist <= 0.25 else (-1 if dist > 0.60 else 0)) if slow and zone else 0
    )
    line, solid = cross(a, b, scale, LINES[t])
    div, median = cross(a, b, scale, DIV[t])
    flow = [z for l in FLOW[t] if (z := segment(a, b, l)) is not None]
    reverse = lateral = False
    if len(flow) == 1:
        forward, left, right = flow[0]
        reverse = forward < -0.40 * scale
        lateral = abs(right - left) > 0.65 * scale + 0.25 * abs(forward)
    return [
        zone,
        len(flow) == 1,
        line,
        div,
        solid,
        median,
        reverse,
        lateral,
        slow,
        parking,
    ]


def measure(base, folder, pairs):
    rows = []
    quality = []
    for s, anchors in ANCHORS.items():
        d = pairs[pairs.seq == s]
        maps = {}
        for t in anchors:
            reg = Camera(base / "camera" / str(t), record(base, s), t)
            maps[t] = list(geometry(folder / "front", reg, record(folder, s), d))
            quality.append(dict(seq=s, anchor=t, **reg.quality))
        for i, r in enumerate(d.itertuples()):
            options = sorted(anchors, key=lambda t: (abs(t - r.start), t))
            key = next((t for t in options if maps[t][i] is not None), None)
            val = cues(key, maps[key][i] if key else None)
            rows.append([r.Index, key or 0, *val])
    fields = [
        "index",
        "anchor",
        "zone",
        "flow",
        "line",
        "div",
        "solid",
        "median",
        "reverse",
        "lateral",
        "slow",
        "parking",
    ]
    return pd.DataFrame(rows, columns=fields).set_index("index").loc[
        pairs.index
    ], pd.DataFrame(quality)
