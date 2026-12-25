"""Optional Crossref metadata refresh. Use an empty local directory outside the repository."""

import json, time, urllib.request, urllib.parse, pathlib, sys

queries = [
    "roadside monocular 3D vehicle localization ground plane",
    "roadside camera trajectory reconstruction vehicle smoothing",
    "traffic surveillance camera non flat road vehicle localization",
    "trajectory data cleaning speed acceleration constraints",
    "Lipschitz regression uniform error multivariate time series",
    "minimum segmentation hereditary property greedy algorithm",
    "maximum feasible subsystem infeasible set cover",
    "robust kalman smoothing outliers convex optimization",
    "set membership estimation bounded errors inconsistent measurements",
    "multi object tracking identity switches localization errors",
    "vehicle trajectory reconstruction outlier smoothing traffic",
    "segmentation of trajectories monotone spatiotemporal criteria",
    "outlier removal using duality maximum consensus fitting",
    "roadside lidar camera calibration spatial temporal alignment",
    "maximum consensus convex optimization infeasible subsystem",
    "set membership estimation outliers bounded error",
    "time series cleaning minimum modification speed",
    "Lipschitz approximation uniform regression acceleration constraints",
    "trajectory rectification optimization I-24 MOTION",
    "trajectory simplification with outliers minimum segments",
    "trajectory uncertainty conformal prediction simultaneous coverage",
    "fixed camera vehicle localization height correction road surface",
]


def run(root):
    if root.resolve().is_relative_to(pathlib.Path(__file__).resolve().parents[2]):
        raise ValueError("keep raw records local")
    root.mkdir(exist_ok=True, parents=True)
    for i, q in enumerate(queries, 1):
        p = root / f"cr{i}.json"
        if p.exists():
            continue
        url = "https://api.crossref.org/works?" + urllib.parse.urlencode(
            {
                "query.title": q,
                "rows": 20,
                "select": "title,DOI,author,issued,container-title,score",
            }
        )
        try:
            data = json.load(urllib.request.urlopen(url, timeout=30))["message"][
                "items"
            ]
            p.write_text(json.dumps(data), encoding="utf8")
            print(i, len(data), flush=True)
        except Exception as e:
            print(i, e, flush=True)
        time.sleep(2)


if __name__ == "__main__":
    run(pathlib.Path(sys.argv[1]))
