"""Compare two KiCad boards read-only. Exit 0 no observed changes, 1 differences, 2 incomplete."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
try:
    import board
except SystemExit as exc:
    print(exc, file=sys.stderr)
    sys.exit(2)


def encode(row):
    return json.dumps(row, sort_keys=True, ensure_ascii=False)


def delta(old, new):
    """Compare multisets, keeping stacked pads and repeated tracks."""
    a, b = (Counter(map(encode, group)) for group in (old, new))
    return {side: [json.loads(x) for x in sorted(items.elements())]
            for side, items in [('removed', a-b), ('added', b-a)] if items}


def changes(a, b):
    return {key: [a[key], b[key]] for key in sorted(a) if a[key] != b[key]}


def load(path):
    if path.suffix != '.kicad_pcb' or not path.is_file():
        raise ValueError(f'Expected KiCad PCB file: {path}')
    data = board.info(board.k.LoadBoard(str(path.resolve())))
    parts = {}
    for part in data['footprints']:
        ref = part.pop('ref')
        if not ref.strip() or '?' in ref or ref in parts:
            raise ValueError(f'{path}: cannot match empty, unannotated or duplicate reference {ref!r}')
        parts[ref] = part
    for track in data['tracks']:
        if track['kind'] != 'via':
            track['start'], track['end'] = sorted((track['start'], track['end']))
    return ({key: data[key] for key in ('variant', 'copper_layers')}, parts, data['tracks'])


def compare(old, new):
    a, left, before = old
    b, right, after = new
    edited = {}
    for ref in sorted(left.keys() & right.keys()):
        first, second = left[ref].copy(), right[ref].copy()
        pads = delta(first.pop('pads'), second.pop('pads'))
        fields = changes(first, second)
        if pads:
            fields['pads'] = pads
        if fields:
            edited[ref] = fields
    return dict(settings=changes(a, b),
                removed={r: left[r] for r in sorted(left.keys()-right.keys())},
                added={r: right[r] for r in sorted(right.keys()-left.keys())},
                edited=edited, tracks=delta(before, after))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('old', 'new', 'output'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    if args.output.suffix != '.json':
        parser.error('Use a fresh .json path')
    try:
        old, new = load(args.old), load(args.new)
        diff = compare(old, new)
        report = dict(version=board.k.GetBuildVersion(), inputs=[str(args.old), str(args.new)],
                      states=[old[0], new[0]], observed_changes=any(diff.values()), diff=diff,
                      limits='Reference matching, absolute mm, loaded board state only. Verify variant exports separately. No zones, board outlines, text, rules, schematic, BOM, custom pad contours or full pad stacks. No release verdict.')
        with args.output.open('x', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print('Changed groups:', ', '.join(k for k, v in diff.items() if v) or 'none within scope')
        return int(report['observed_changes'])
    except Exception as exc:
        print(f'Incomplete comparison: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
