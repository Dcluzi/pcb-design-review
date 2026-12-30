"""Independent acceptance policy for the bundled RC fixture (standard library)."""
import csv
import json
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = json.loads((ROOT / 'assets/rc-contract.json').read_text(encoding='utf8'))


def expected_pins():
    return {f'{ref}.{n}': net for ref, (_, _, pins) in CONTRACT['parts'].items()
            for n, net in enumerate(pins, 1)}


def check_audit(summary):
    if summary['issues'] or not all(summary[k] is True for k in
                                    ('project', 'pcb', 'sch', 'parity', 'refill')):
        raise ValueError('Incomplete audit or missing parity/refill')
    failures = []
    for name in ('erc', 'violations', 'unconnected_items', 'schematic_parity'):
        counts = summary['counts'][name]
        if not isinstance(counts, dict):
            raise ValueError('Invalid audit counters')
        if counts:
            failures.append(f'{name}: {counts}')
    for name, allowed in CONTRACT['allowed_ignored'].items():
        extra = {row['key'] for row in summary['ignored'][name]} - set(allowed)
        if extra:
            failures.append(f'{name}: unexpected ignored checks {sorted(extra)}')
    return failures


def check_exports(folder, parts):
    root = ET.parse(folder / 'checks/nets.xml')
    expected = CONTRACT['parts']
    failures = []
    components = root.findall('./components/comp')
    if sorted(c.attrib['ref'] for c in components) != sorted(expected):
        failures.append('schematic: component set')
    for c in components:
        ref = c.attrib['ref']
        if ref in expected and [c.findtext('value'), c.findtext('footprint')] != expected[ref][:2]:
            failures.append(f'{ref}: schematic value or footprint')
        if c.find('property[@name="dnp"]') is not None:
            failures.append(f'{ref}: schematic DNP')
    nodes = [(p.attrib['ref'] + '.' + p.attrib['pin'], net.attrib['name'])
             for net in root.findall('./nets/net') for p in net.findall('node')]
    if sorted(nodes) != sorted(expected_pins().items()):
        failures.append('schematic: pin mapping')
    for name, field in [('bom', 'Refs'), ('pos', 'Ref')]:
        with (folder / (name + '.csv')).open(encoding='utf-8-sig', newline='') as stream:
            rows = list(csv.DictReader(stream))
        refs = [r[field] for r in rows]
        if sorted(refs) != sorted(expected):
            failures.append(f'{name}: expected {sorted(expected)}, got {sorted(refs)}')
        for row in rows:
            ref = row[field]
            if ref not in expected:
                continue
            value, footprint, _ = expected[ref]
            if name == 'bom':
                if (row['Value'], row['Footprint'], row['Qty'], row['DNP']) != (value, footprint, '1', ''):
                    failures.append(f'{ref}: BOM fields')
            elif ref in parts:
                # Default KiCad CSV is X right, Y up relative to the page origin.
                part = parts[ref]
                x, y = part['xy']
                if ((row['Val'], row['Package'], row['Side']) != (value, footprint.split(':')[1], 'top')
                        or (float(row['PosX']), -float(row['PosY'])) != (x, y)
                        or (float(row['Rot']) - part['deg']) % 360):
                    failures.append(f'{ref}: position export')
    return failures


def check_board(data, *, guarded=False):
    errors = []
    parts = {p['ref']: p for p in data['footprints']}
    if sorted(p['ref'] for p in data['footprints']) != sorted(CONTRACT['parts']):
        errors.append('PCB: component set')
    if data['variant'] or data['copper_layers'] != 2 or data['zones'] != int(guarded):
        errors.append('PCB: unexpected variant, layer count or zone count')
    if guarded:
        errors.extend(data['guard']['failures'])
    pins = []
    for ref, p in parts.items():
        if ref not in CONTRACT['parts']:
            continue
        if [p['value'], p['id']] != CONTRACT['parts'][ref][:2]:
            errors.append(f'{ref}: PCB value or footprint')
        if p['dnp'] or p['exclude_pos'] or p['exclude_bom']:
            errors.append(f'{ref}: PCB DNP or excluded')
        if p['side'] != 'F.Cu':
            errors.append(f'{ref}: wrong side')
        if ref in CONTRACT['fixed'] and [*p['xy'], p['deg']] != CONTRACT['fixed'][ref]:
            errors.append(f'{ref}: fixed pose changed')
        pins.extend((ref + '.' + pad['pin'], pad['net']) for pad in p['pads'])
    if sorted(pins) != sorted(expected_pins().items()):
        errors.append('PCB: pin mapping')
    x, y, w, h = CONTRACT['rectangle_mm']
    corners = [[x, y], [x+w, y], [x+w, y+h], [x, y+h]]
    edges = sorted(sorted(pair) for pair in zip(corners, corners[1:] + corners[:1]))
    if data['edges'] != edges:
        errors.append('PCB: board outline')
    totals = {}
    for t in data['tracks']:
        if t['kind'] != 'segment' or t['layer'] != 'F.Cu':
            errors.append('PCB: only front segments permitted')
            continue
        if t['width_mm'] < CONTRACT['min_width_mm']:
            errors.append(f"{t['net']}: width {t['width_mm']} mm at {t['start']}")
        totals[t['net']] = totals.get(t['net'], 0) + t['length_mm']
    if set(totals) != set(expected_pins().values()):
        errors.append('PCB: routed networks')
    return parts, errors, {n: round(v, 6) for n, v in sorted(totals.items())}
