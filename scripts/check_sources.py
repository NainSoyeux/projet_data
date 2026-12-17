#!/usr/bin/env python3
"""Vérifie que les sources locales correspondent au cliché utilisé pour le jalon 2."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path, *, compressed: bool = False) -> str:
    digest = hashlib.sha256()
    opener = gzip.open if compressed else Path.open
    with opener(path, 'rb') as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def rows_sha256(path: Path) -> str:
    row_hashes = []
    with gzip.open(path, 'rt', encoding='utf-8', newline='') as source:
        for row in csv.reader(source):
            encoded = json.dumps(row, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
            row_hashes.append(hashlib.sha256(encoded).digest())
    digest = hashlib.sha256()
    for row_hash in sorted(row_hashes):
        digest.update(row_hash)
    return digest.hexdigest()


def matches(path: Path, details: dict) -> bool:
    if not path.is_file():
        return False
    try:
        if 'content_sha256' in details:
            return (sha256(path, compressed=True) == details['content_sha256'] or
                    'rows_sha256' in details and rows_sha256(path) == details['rows_sha256'])
        return path.stat().st_size == details['bytes'] and sha256(path) == details['sha256']
    except (OSError, EOFError):
        return False


def check(directory: Path, manifest: Path) -> list[str]:
    expected = json.loads(manifest.read_text(encoding='utf-8'))
    problems = []
    for filename, details in expected.items():
        path = directory / filename
        if not path.is_file():
            problems.append(f'Absent : {path}')
        elif not matches(path, details):
            problems.append(f'Contenu ou empreinte différente : {path}')
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=ROOT / 'data/sources')
    parser.add_argument('--manifest', type=Path, default=ROOT / 'config/source_manifest.json')
    args = parser.parse_args()
    problems = check(args.directory, args.manifest)
    if problems:
        raise SystemExit('\n'.join(problems) + '\nVoir README.md pour la liste des fichiers attendus.')
    print('Sources conformes au cliché du jalon 2')


if __name__ == '__main__':
    main()
