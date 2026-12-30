"""Front-layer RC fanout with 45 degree end bends and a shared OUT spine."""
from math import dist


def fanout(pads):
    paths = []

    def add(net, points):
        paths.append([net, 'F.Cu', 0.25, points])

    for net, start, end in [('/IN', 'J1.1', 'R1.1'), ('/GND', 'J1.3', 'C1.2')]:
        a, b = pads[start], pads[end]
        bend = [round(b[0] - abs(b[1] - a[1]), 6), a[1]]
        if bend[0] <= a[0]:
            raise ValueError('Insufficient space for 45 degree bend')
        add(net, [a, bend, b] if bend != b else [a, b])
    origin = pads['J1.2']
    taps = [pads['R1.2'], pads['C1.1']]
    xs = sorted({p[0] for p in taps})
    if xs[0] <= origin[0] or not taps[0][1] < origin[1] < taps[1][1]:
        raise ValueError('Unsupported OUT topology')
    add('/OUT', [origin] + [[x, origin[1]] for x in xs])
    for p in taps:
        add('/OUT', [[p[0], origin[1]], p])
    return paths


def estimate(paths):
    return round(sum(dist(a, b) for _, _, _, pts in paths
                     for a, b in zip(pts, pts[1:])), 6)
