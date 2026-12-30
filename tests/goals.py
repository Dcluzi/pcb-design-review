"""Run each goal action in a fresh process, including restart and drift cases."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def call(folder, action, expected, *extra):
    result = subprocess.run([sys.executable, '-B', ROOT / 'scripts/goal.py', action, folder, *extra],
                            capture_output=True, text=True, timeout=600)
    data = json.loads(result.stdout)
    if (result.returncode, data['status'], data.get('tested')) != expected:
        raise AssertionError((expected, data, result.stderr[-500:]))
    print(folder.name, action, data['status'], data.get('tested'), flush=True)
    return data


def main():
    p = argparse.ArgumentParser()
    p.add_argument('out', type=Path)
    p.add_argument('--libs', type=Path, default=Path('/usr/share/kicad'))
    args = p.parse_args()
    root = args.out.resolve()
    root.mkdir(parents=True)
    for name, target in [('hit', '15'), ('miss', '10')]:
        f = root / name
        call(f, 'init', (10, 'continue', 0), '--budget', '2', '--target-mm', target,
             '--libs', args.libs)
        call(f, 'status', (10, 'continue', 0))
        call(f, 'step', (11, 'recheck', 1) if name == 'hit' else (10, 'continue', 1))
        expected = (0, 'achieved', 1) if name == 'hit' else (1, 'exhausted', 2)
        data = call(f, 'step', expected)
        if bool(data['selected']) != (name == 'hit'):
            raise AssertionError(data)
        state = (f / 'checkpoint.json').read_bytes()
        call(f, 'step', expected)
        if state != (f / 'checkpoint.json').read_bytes():
            raise AssertionError('terminal state altered')
        if name == 'hit':
            (f / 'final/evaluation.json').unlink()
        else:
            (f / 'goal.json').write_text('{}')
        call(f, 'step', (2, 'needs_review', None))
    print('PASS: resumed search, final check, budget, terminal idempotence and drift')


if __name__ == '__main__':
    main()
