"""Verify the PoseFit H30 release files before launch (read-only).

Checks
  1. Every H30 source/model file listed in desktop/RELEASE_SHA256SUMS.txt (byte-exact H30).
  2. Optionally (--deps) every vendored Qt file listed in
     runs/posefit_09g7_release_v1/dependency_manifest.json (the same list H30's
     environment_guard checks at startup).
Exit code 0 = PASS, 1 = FAIL. Nothing is modified.
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys

DESKTOP = Path(__file__).resolve().parents[1]
RELEASE = DESKTOP / 'runs' / 'posefit_09g7_release_v1'


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def check_sources():
    bad = []
    lines = (DESKTOP / 'RELEASE_SHA256SUMS.txt').read_text(encoding='utf-8').split('\n')
    entries = [line.split('  ', 1) for line in lines if line.strip()]
    for digest, rel in entries:
        p = DESKTOP / rel
        if not p.is_file():
            bad.append('MISSING ' + rel)
        elif sha256(p) != digest:
            bad.append('CHANGED ' + rel)
    return len(entries), bad


def check_deps():
    manifest = json.loads((RELEASE / 'dependency_manifest.json').read_text(encoding='utf-8'))
    bad = []
    for rel, item in manifest['files'].items():
        p = RELEASE / rel
        if not p.is_file():
            bad.append('MISSING ' + rel)
        elif p.stat().st_size != item['bytes'] or sha256(p) != item['sha256']:
            bad.append('CHANGED ' + rel)
    return len(manifest['files']), bad


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--deps', action='store_true', help='also verify the vendored Qt files')
    args = parser.parse_args()
    ok = True
    n, bad = check_sources()
    print(f'H30 source/model files: {n - len(bad)}/{n} match')
    for b in bad[:20]:
        print('  ' + b)
    ok &= not bad
    if args.deps:
        n, bad = check_deps()
        print(f'Vendored Qt files: {n - len(bad)}/{n} match')
        for b in bad[:20]:
            print('  ' + b)
        ok &= not bad
    print('VERIFY_RELEASE_PASS' if ok else 'VERIFY_RELEASE_FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
