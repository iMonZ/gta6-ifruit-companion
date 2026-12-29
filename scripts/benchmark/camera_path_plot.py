"""Draw the first paired default window from a validated camera_path trace."""
import argparse
from bisect import bisect_right
import gzip
import json
import math

from camera_age import timeline
from camera_path import compare, control


def plot(window):
    stop = window["stop"]
    streams = {p["device"]: timeline(p["handoffs"], p["clocks"], 0, stop)[1]
               for p in window["phones"]}
    source, received = zip(*window["local"])
    desktop = [t - source[bisect_right(received, t) - 1] for t in range(0, stop, 10_000)]
    replies = control(window)[1]
    tracks = [("Fold7", streams["Fold7"], "#116490"),
              ("REDMAGIC", streams["REDMAGIC"], "#8c4379"),
              ("Desktop", desktop, "#147459")]
    peak = max(max(max(ages) for _, ages, _ in tracks), max(rtt for _, rtt in replies))
    scale = max(500, math.ceil(peak / 250_000) * 250)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 650" role="img" aria-labelledby="title desc">',
           '<title id="title">Camera picture age and router round trips</title>',
           '<desc id="desc">Three aligned picture age traces and router replies on the same millisecond scale. '
           'The first two tracks measure phone decoder handoff. The third uses the desktop relay stream. '
           'The fourth plots each reply at receipt.</desc>',
           '<rect width="1080" height="650" fill="#f8fafc"/>',
           '<g font-family="DejaVu Sans, sans-serif" fill="#1a3143" font-size="15">',
           '<text x="28" y="38" font-size="24" font-weight="bold">Camera Pro · two phones on Wi-Fi</text>',
           '<text x="28" y="66">First paired run with default pacing. Each picture ages until a newer one arrives.</text>']

    def x(t):
        return round(176 + 870 * t / stop, 1)

    for seconds in range(0, stop // 1_000_000 + 1, 2):
        pos = x(seconds * 1_000_000)
        svg.append(f'<path d="M{pos} 90V580" stroke="#dce4ec"/>')
        svg.append(f'<text x="{pos}" y="603" text-anchor="middle">{seconds}s</text>')
    for i, (name, ages, color) in enumerate(tracks + [("Router", None, "#ae4f0a")]):
        base = 199 + 127 * i
        svg.append(f'<text x="28" y="{base-69}" font-weight="bold" fill="{color}">{name}</text>')
        label = "Picture age" if ages else "Round trip"
        svg.append(f'<text x="28" y="{base-48}">{label}</text>')
        svg.append(f'<path d="M176 {base}H1046" stroke="#aababf"/>')
        svg.append(f'<text x="164" y="{base-95}" text-anchor="end" font-size="12">{scale} ms</text>')
        if ages:
            y = round(base - 25000 / scale, 1)
            svg.append(f'<path d="M176 {y}H1046" stroke="#677987" stroke-dasharray="5 4"/>')
            points = " ".join(f"{x(j*10_000)},{base-max(ages[j:j+5])/(10*scale):.1f}"
                              for j in range(0, len(ages), 5))
            svg.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>')
        else:
            for t, rtt in replies:
                svg.append(f'<circle cx="{x(t)}" cy="{base-rtt/(10*scale):.1f}" r="3.1" fill="{color}"/>')
    svg.append('<text x="28" y="635">Lines show peak age per 50 ms. Dashes mark 250 ms. Dots mark router replies at receipt.</text>')
    return "\n".join(svg + ["</g></svg>"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace")
    args = parser.parse_args()
    with gzip.open(args.trace, "rt") as stream:
        windows = json.load(stream)
    list(compare(windows))
    print(plot(next(w for w in windows if w["mode"] == "default" and len(w["phones"]) == 2)))
