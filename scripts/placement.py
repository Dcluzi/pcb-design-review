"""Deterministic, bounded pose search for the bundled two-passive RC fixture."""
from itertools import product


def candidates():
    # Each part has five X coordinates and two orientations. Keep pin rows fixed.
    columns = [98.5, 99.5, 100.5, 101.5, 102.5]
    for rx, cx, rdeg, cdeg in product(columns, columns, (-90, 0), (-90, 180)):
        yield {'R1': [rx, 87.46, rdeg], 'C1': [cx, 92.54, cdeg]}
