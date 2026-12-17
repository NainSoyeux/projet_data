#!/usr/bin/env python3
"""Vérifie que les sources locales correspondent au cliché utilisé pour le jalon 2."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def check(directory: Path, manifest: Path) -> list[str]:
    expected = json.loads(manifest.read_text(encoding='utf-8'))
    problems = []
    for filename, details in expected.items():
        path = directory / filename
        if not path.is_file():
            problems.append(f'Absent : {path}')
        elif path.stat().st_size != details['bytes']:
            problems.append(f'Taille différente : {path}')
        elif sha256(path) != details['sha256']:
            problems.append(f'Empreinte SHA-256 différente : {path}')
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=ROOT / 'data/sources')
    parser.add_argument('--manifest', type=Path, default=ROOT / 'config/source_manifest.json')
    args = parser.parse_args()
    problems = check(args.directory, args.manifest)
    if problems:
        raise SystemExit('\n'.join(problems) + '\nVoir docs/sources.md pour obtenir les fichiers attendus.')
    print('Sources conformes au cliché du jalon 2')


if __name__ == '__main__':
    main()
