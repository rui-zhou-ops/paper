"""Generate a label-blind, on-demand anchor review page from frozen offline tracks."""

import argparse
import json
from pathlib import Path

import pandas as pd

from chains import build

HERE = Path(__file__).resolve().parent
HOST = "https://huggingface.co/datasets/mythrise66/UAV_6G/resolve/main/uavdt_yolo/images/test/"


def generate(toolkit, out):
    raw = pd.read_csv(HERE / "results/SORT30_top.csv.gz").drop(columns="audit")
    groups = build(raw, 2, 0.25)
    events = raw.query("delay==0")[["seq", "new", "start"]]
    queue = events.merge(
        raw[raw.delay == 2][["seq", "new", "old"]],
        on=["seq", "new"],
        how="left",
        validate="one_to_one",
    )
    ids = {(t.seq, t.new): f"V{i:04d}" for i, t in enumerate(queue.itertuples(), 1)}
    plain = {
        ids[t.seq, t.new]: [
            t.seq,
            int(t.old) if pd.notna(t.old) else -1,
            t.new,
            t.start,
        ]
        for t in queue.itertuples()
    }
    tracks = {}

    def make_edge(edge):
        if edge.seq not in tracks:
            path = toolkit / "RES_MOT/FRCNN/SORT" / f"{edge.seq}.txt"
            seq = pd.read_csv(path, header=None).sort_values(0)
            tracks[edge.seq] = {i: g for i, g in seq.groupby(1)}
        by_id = tracks[edge.seq]
        before = by_id[edge.old]
        before = before[before[0] < edge.start]
        after = by_id[edge.new]
        after = after[after[0] <= edge.start + 2]

        def box(r):
            return {
                "frame": int(r[0]),
                "path": f"{edge.seq}/img{int(r[0]):06d}.jpg",
                "box": [round(float(v), 1) for v in r.iloc[2:6]],
            }

        return {
            "id": ids[edge.seq, edge.new],
            "seq": edge.seq,
            "old": edge.old,
            "new": edge.new,
            "start": edge.start,
            "score": edge.score,
            "before": [box(before.iloc[-3]), box(before.iloc[-1])],
            "after": [box(after.iloc[i]) for i in sorted({0, len(after) - 1})],
        }

    singles = [
        ids[g[0].seq, g[0].new] for g in groups if len(g) == 1 and g[0].score >= 0.70
    ]
    groups = [[make_edge(r) for r in g] for g in groups if len(g) > 1]
    html = (HERE.parent / "review.html").read_text()
    html = html.replace("轨迹身份复核", "轨迹链复核").replace(
        "车辆身份复核", "轨迹链复核"
    )
    html = html.replace("断点两侧是同一辆车吗？", "最可疑的断点两侧是同一辆车吗？")
    html = html.replace(
        "本页用于复核候选连接，不显示模型答案。",
        "图片从 Hugging Face 按需加载。先核对一处断点。选同一辆车后，系统可建议接回两侧各最多 3 处相邻断点。选不同或无法判断时拆开重查。",
    )
    html = html.replace(
        "记录只保存在本机浏览器",
        "页面仅处理多断点链，剩余需单独处理的事件也会列入 CSV。记录只保存在本机浏览器",
    )
    html = html.replace(
        '<div id="progress">', '<div id="stats" class="muted"></div><div id="progress">'
    )
    html = html.replace(
        "const cases=__CASES__;",
        "const groups=" + json.dumps(groups, separators=(",", ":")) + ";",
    )
    html = html.replace(
        "const images=__IMAGES__;",
        "const ledger=" + json.dumps(plain, separators=(",", ":")) + ";",
    )
    html = html.replace(
        "'data:image/jpeg;base64,'+images[o.path]", json.dumps(HOST) + "+o.path"
    )
    html = (
        html[: html.index("const store=")]
        + (HERE / "workflow.js").read_text()
        + html[html.index("function pause()") :]
    )
    html = html.replace(
        "const count=Object.keys(data).length;",
        "const count=cases.filter(c=>data[c.id]).length;",
    )
    html = html.replace(
        "'已复核 '+count+' / '+cases.length",
        "'已复核 '+count+' 处 · 当前还需 '+(cases.length-count)+' 处'",
    )
    html = html.replace(
        "status();let n=cases.findIndex",
        "refresh();index=cases.findIndex(x=>x.id===c.id);status();let n=cases.findIndex",
    )
    html = html.replace(
        "全部复核完成。请导出 CSV 文件。",
        "本轮锚点已复核。请导出 CSV，未决事件需单独处理。",
    )
    html = html.replace(
        "const rows=['id,sequence,old,new,start,answer,view_ms,edits'];",
        """const rows=['id,sequence,old,new,start,status,anchor_id,answer,view_ms,edits'];
    for(const [id,info] of Object.entries(ledger)){
      const q=state[id]||['individual',''],r=data[id];
      rows.push([id,...info,...q,r?.answer||'',r?.ms||0,r?.edits||0].join(','));
    }""",
    )
    html = (
        html[: html.index(" for(const c of cases){const r=data[c.id]")]
        + html[html.index(" const url=URL.createObjectURL") :]
    )
    html = html.replace(
        "const store=", "const singles=" + json.dumps(singles) + ";\nconst store="
    )
    html = html.replace(
        '<div id="stats"',
        '<label class="muted"><input id="extra" type="checkbox"> 试算同段视频的独立连接（该段全部锚点查完，至少 10 处、通过率 ≥ 70%、候选分数 ≥ 0.70）</label><div id="stats"',
    )
    html = html.replace("uavdt-review.csv", "chain-review.csv")
    out.write_text(html, encoding="utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--toolkit", type=Path, required=True)
    p.add_argument("--out", type=Path, default=HERE / "review_chains.html")
    args = p.parse_args()
    generate(args.toolkit, args.out)
