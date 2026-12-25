"""Display the previous observed frame on a 25 Hz grid without interpolating positions."""

from pathlib import Path
from bisect import bisect_right
import sys, math, json, subprocess
from imageio_ffmpeg import get_ffmpeg_exe


def run(path):
    assert not path.resolve().is_relative_to(Path(__file__).resolve().parents[2])
    folder = path / "clip"
    times = json.loads((folder / "times.json").read_text())
    assert times[0] == 0 and all(a < b for a, b in zip(times, times[1:]))
    total = math.ceil(times[-1] * 25) + 3
    dest = path / "trajectory.mp4"
    cmd = [
        get_ffmpeg_exe(),
        "-v",
        "error",
        "-n",
        "-f",
        "image2pipe",
        "-framerate",
        "25",
        "-vcodec",
        "mjpeg",
        "-i",
        "pipe:0",
        "-an",
        "-pix_fmt",
        "yuv420p",
        "-vcodec",
        "libx264",
        "-crf",
        "18",
        "-preset",
        "veryfast",
        "-movflags",
        "+faststart",
        str(dest),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
        for n in range(total):
            j = bisect_right(times, n / 25 + 1.0e-8) - 1
            enc.stdin.write((folder / ("frame%04d.jpg" % j)).read_bytes())
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("encoding failed")
    subprocess.run(
        [
            get_ffmpeg_exe(),
            "-v",
            "error",
            "-xerror",
            "-i",
            str(dest),
            "-f",
            "null",
            "-",
        ],
        check=True,
    )
    print("Decoded", total, "frames,", total / 25, "s, bytes", dest.stat().st_size)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
