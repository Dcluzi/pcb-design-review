"""Independent geometry checks for the protected RC exchange fixture only."""
import math

from board import k, xy, mm


def gap(a, b):
    """Minimum distance in mm from segment to closed [98,100] x [89,91]."""
    lo, hi = 0., 1.
    for start, end, lower, upper in zip(a, b, (98, 89), (100, 91)):
        d = end - start
        if not d:
            if not lower <= start <= upper:
                break
        else:
            t, u = sorted(((lower-start)/d, (upper-start)/d))
            lo, hi = max(lo, t), min(hi, u)
    else:
        if lo <= hi:
            return 0.
    distances = [math.hypot(max(98-x, 0, x-100), max(89-y, 0, y-91)) for x, y in (a, b)]
    dx, dy = b[0]-a[0], b[1]-a[1]
    for x, y in ((98, 89), (100, 89), (100, 91), (98, 91)):
        t = ((x-a[0])*dx + (y-a[1])*dy) / (dx*dx + dy*dy or 1)
        if 0 < t < 1:
            distances.append(math.hypot(x-a[0]-t*dx, y-a[1]-t*dy))
    return min(distances)


def inspect(path):
    b = k.LoadBoard(str(path))
    zones = list(b.Zones())
    failures, locked, margins = [], [], []
    area_ok = False
    if len(zones) == 1:
        z = zones[0]
        poly = z.Outline()
        if poly.OutlineCount() == 1 and not poly.HoleCount(0):
            ring = poly.Outline(0)
            points = [xy(ring.CPoint(i)) for i in range(ring.PointCount())]
            area_ok = (z.GetIsRuleArea() and z.GetZoneName() == 'RC_KEEP'
                       and list(z.GetLayerSet().Seq()) == [k.F_Cu]
                       and z.GetDoNotAllowTracks() and z.GetDoNotAllowVias()
                       and not (z.GetDoNotAllowPads() or z.GetDoNotAllowFootprints()
                                or z.GetDoNotAllowZoneFills())
                       and points == [[98, 89], [100, 89], [100, 91], [98, 91]])
    if not area_ok:
        failures.append('keepout_definition')
    for t in b.GetTracks():
        if isinstance(t, (k.PCB_VIA, k.PCB_ARC)) or t.GetLayer() != k.F_Cu:
            failures.append('unsupported_copper')
            continue
        a, c, width = xy(t.GetStart()), xy(t.GetEnd()), mm(t.GetWidth())
        if t.IsLocked():
            locked.append([t.GetNetname(), width, sorted([a, c])])
        margin = gap(a, c) - width/2
        margins.append(margin)
        if margin <= 1e-9:
            failures.append('keepout_contact:' + t.GetNetname())
    if locked != [['/IN', 0.25, [[95, 87.46], [99, 87.46]]]]:
        failures.append('locked_copper')
    return dict(locked=locked, area_ok=area_ok, failures=failures,
                gap_mm=round(min(margins), 7) if margins else None)
