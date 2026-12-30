"""Generate and route only the bundled RC fixture. See references/freerouting.md."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from board import k, vec, xy
from constraints import ROOT
from evaluate import dump, evaluate, read_board, snapshot

JAR_SHA = 'a2929fe37767a71d119f52ac99a1615a9aa2b0538742fa514ddafd72a7785729'
ITEM_ORDER_SEED = 42
OPTIONS = ['-de', 'filter.dsn', '-do', 'filter.ses', '--gui.enabled=false',
           '--api_server.enabled=false', '--profile.allow_telemetry=false',
           '--usage_and_diagnostic_data.disable_analytics=true', '--router.max_threads=1',
           f'--router.autorouter.item_order_seed={ITEM_ORDER_SEED}',
           '--router.autorouter.max_passes=10', '--router.layers.routable=true,false']


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seed(out, libs, guarded):
    folder = out / 'source'
    with (out / 'draft.log').open('x') as log:
        subprocess.run([sys.executable, '-B', ROOT / 'scripts/draft.py', ROOT / 'assets/filter.json',
                        folder, '--symbols', libs / 'symbols', '--template', libs / 'template',
                        '--footprints', libs / 'footprints'], check=True, timeout=180,
                       stdout=log, stderr=subprocess.STDOUT)
    project = folder / 'filter.kicad_pro'
    baseline = evaluate(project, out / 'baseline')
    if baseline['status'] != 'pass':
        raise ValueError('Invalid RC baseline')
    pcb = project.with_suffix('.kicad_pcb')
    b = k.LoadBoard(str(pcb))
    kept = 0
    for t in list(b.GetTracks()):
        if t.IsLocked():
            raise ValueError('Unexpected original lock')
        if (guarded and t.GetNetname() == '/IN' and xy(t.GetStart()) == [95, 87.46]
                and xy(t.GetEnd()) == [99, 87.46]):
            t.SetLocked(True)
            kept += 1
        else:
            b.Delete(t)
    if guarded:
        z = k.ZONE(b)
        z.SetIsRuleArea(True)
        z.SetZoneName('RC_KEEP')
        z.SetLayer(k.F_Cu)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        z.SetDoNotAllowZoneFills(False)
        ring = k.SHAPE_LINE_CHAIN()
        for point in [(98, 89), (100, 89), (100, 91), (98, 91)]:
            ring.Append(vec(point))
        ring.SetClosed(True)
        z.AddPolygon(ring)
        b.Add(z)
    dest = snapshot(project, out / 'input')
    blank = dest.with_suffix('.kicad_pcb')
    if kept != int(guarded) or not k.SaveBoard(str(blank), b, True):
        raise ValueError('Could not create input')
    if guarded:
        from rc_guard import inspect
        if inspect(blank)['failures']:
            raise ValueError('Invalid input guard')
    dsn = out / 'filter.dsn'
    if not k.ExportSpecctraDSN(b, str(dsn)):
        raise ValueError('DSN export failed')
    data = dsn.read_text()
    if (data.count('(wire ') != kept or data.count('(type fix)') != kept
            or data.count('(keepout ') != kept):
        raise ValueError('DSN constraints lost')
    return dest, read_board(pcb), baseline['length_mm']


def solve(args, out, report):
    jar = args.jar.resolve()
    if digest(jar) != JAR_SHA:
        raise ValueError('Expected official Freerouting 2.6.0 jar')
    java = shutil.which(args.java)
    if not java:
        raise ValueError('Provide --java /path/to/java (JRE 25)')
    java = str(Path(java).resolve())
    env = dict(PATH=os.defpath, LANG='C.UTF-8', HOME=str(out))
    argv = [sys.executable, '-I', '-B', str(ROOT / 'scripts/offline_java.py'), java]
    version = subprocess.run(argv + ['-version'], env=env, capture_output=True,
                             check=True, text=True, timeout=20).stderr.splitlines()[0]
    cmd = argv + ['-Djava.awt.headless=true', '-jar', str(jar), *OPTIONS,
                  '--user_data_path=' + str(out / 'settings')]
    report.update(router='Freerouting 2.6.0', jar_sha256=JAR_SHA, java=version, command=cmd,
                  item_order_seed=ITEM_ORDER_SEED, socket_filter=True)
    start = time.monotonic()
    try:
        with (out / 'router.log').open('x') as log:
            process = subprocess.run(cmd, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT,
                                     timeout=90)
            report['exit'] = process.returncode
            process.check_returncode()
    finally:
        report['solver_wall_s'] = round(time.monotonic() - start, 3)
    trace = (out / 'router.log').read_text()
    if (digest(jar) != JAR_SHA or 'Freerouting v2.6.0' not in trace
            or 'finished with state: COMPLETED' not in trace
            or any('WARN' in line and 'GUI is disabled' not in line or 'ERROR' in line
                   for line in trace.splitlines())):
        raise ValueError('Check solver warnings, completion and executable hash')


def review(project, ses, out, before, guarded):
    candidate = snapshot(project, out / 'candidate')
    target = candidate.with_suffix('.kicad_pcb')
    b = k.LoadBoard(str(target))
    if not k.ImportSpecctraSES(b, str(ses)) or not k.SaveBoard(str(target), b, True):
        raise ValueError('KiCad SES import or save failed')
    after = read_board(target)
    changes = [field for field in ('edges', 'copper_layers', 'footprints', 'variant')
               if before[field] != after[field]]
    for source in project.parent.iterdir():
        if source.suffix in ('.kicad_pro', '.kicad_sch') or source.name in ('fp-lib-table','sym-lib-table'):
            if digest(source) != digest(candidate.parent / source.name):
                changes.append(source.name)
    r = evaluate(candidate, out / 'review', guarded=guarded)
    if changes:
        r['failures'].extend('drift:' + f for f in changes)
        r['status'] = 'reject'
    r.pop('source', None)
    r['geometry'] = sorted([t['net'], t['layer'], t['width_mm'], sorted([t['start'], t['end']])]
                           for t in after['tracks'] if t['kind'] == 'segment')
    return r


def evidence(folder):
    files = [folder / name for name in ('filter.dsn', 'filter.ses', 'router.log', 'review/evaluation.json')]
    for stage in ('input', 'candidate'):
        files.extend(folder / stage / n for n in ('filter.kicad_pro', 'filter.kicad_sch',
                     'filter.kicad_pcb', 'fp-lib-table', 'sym-lib-table'))
    return {str(p.relative_to(folder)): digest(p) for p in files}


def code_version():
    files = [*sorted((ROOT / 'scripts').glob('*.py')),
             ROOT / 'assets/filter.json', ROOT / 'assets/rc-contract.json']
    return {str(p.relative_to(ROOT)): digest(p) for p in files}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path)
    p.add_argument('--libs', type=Path, default=Path('/usr/share/kicad'))
    p.add_argument('--guarded', action='store_true')
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--jar', type=Path)
    mode.add_argument('--ses', type=Path, help='Recheck a session without executing Java')
    mode.add_argument('--recheck', type=Path, help='Fresh import and compare to a successful solve directory')
    p.add_argument('--java', default='java')
    args = p.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)
    operation = 'solve' if args.jar else ('recheck' if args.recheck else 'import')
    report = dict(status='unknown', guarded=args.guarded, mode=operation,
                  kicad=k.GetBuildVersion())
    try:
        report['code'] = code_version()
        if args.recheck:
            source = args.recheck.resolve()
            saved = json.loads((source / 'run.json').read_text())
            if (saved['mode'] != 'solve' or saved['status'] != 'pass'
                    or saved['guarded'] != args.guarded or saved['code'] != report['code']
                    or saved['evidence'] != evidence(source) or saved['jar_sha256'] != JAR_SHA):
                raise ValueError('Invalid solve, changed evidence, profile or code')
            args.ses = source / 'filter.ses'
        project, before, length = seed(out, args.libs.resolve(), args.guarded)
        dsn, ses = out / 'filter.dsn', out / 'filter.ses'
        report.update(dsn_sha256=digest(dsn), original_unprotected_mm=length)
        if args.jar:
            solve(args, out, report)
        else:
            shutil.copyfile(args.ses, ses)
        if not ses.stat().st_size or digest(dsn) != report['dsn_sha256']:
            raise ValueError('Missing SES or changed DSN')
        report['ses_sha256'] = digest(ses)
        result = review(project, ses, out, before, args.guarded)
        report['result'] = result
        if digest(ses) != report['ses_sha256']:
            raise ValueError('Session changed during import')
        if args.jar:
            report['evidence'] = evidence(out)
        if code_version() != report['code']:
            raise ValueError('Code changed during run')
        if args.recheck and (report['ses_sha256'] != saved['ses_sha256']
                             or result != saved['result'] or saved['evidence'] != evidence(source)):
            raise ValueError('Recheck disagrees or evidence changed')
        report['status'] = result['status']
    except Exception as exc:
        report['error'] = str(exc)
    dump(out / 'run.json', report)
    print(json.dumps({field: report.get(field) for field in ('status', 'mode', 'guarded', 'error')}
                     | {field: report.get('result', {}).get(field) for field in ('length_mm', 'failures')}))
    return {'pass': 0, 'reject': 1, 'unknown': 2}[report['status']]


if __name__ == '__main__':
    raise SystemExit(main())
