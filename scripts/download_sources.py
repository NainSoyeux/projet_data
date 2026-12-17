#!/usr/bin/env python3
"""Télécharge les clichés INPI, Sirene et BODACC requis par le projet."""

from __future__ import annotations

import argparse
import json
import os
import shutil
from datetime import date
from ftplib import FTP
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

from bodacc import extract_bodacc_collective_extract
from check_sources import matches
from sirene import extract_sirene_sector_SOURCE_URL

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'config/source_manifest.json'
DESTINATION = ROOT / 'data/sources'
INPI_FILENAME = 'stock_RNE_comptes_annuels_NIVEAU1_20260320_1400.zip'
SIRENE_FILENAME = 'sirene_historique_20261201.parquet'
BODACC_RANGES = {
    **{str(year): (date(year, 1, 1), date(year + 1, 1, 1))
       for year in range(2017, 2024)},
    '2024_2025': (date(2024, 1, 1), date(2026, 1, 1)),
    '2026': (date(2026, 1, 1), date(2026, 12, 11)),
}


def verify(path: Path, details: dict) -> None:
    if not matches(path, details):
        raise ValueError(f'Le fichier téléchargé ne correspond pas au cliché du projet : {path}')


def fetch_sirene(target: Path, details: dict) -> None:
    temporary = target.with_name(target.name + '.part')
    temporary.unlink(missing_ok=True)
    try:
        request = Request(extract_sirene_sector_SOURCE_URL,
                          headers={'User-Agent': 'projet-data/1.0'})
        with urlopen(request, timeout=180) as response, temporary.open('wb') as output:
            shutil.copyfileobj(response, output, length=8 * 1024 * 1024)
        verify(temporary, details)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def load_env(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        key, separator, value = line.partition('=')
        if not separator:
            raise ValueError(f'Ligne .env invalide : {key}')
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        values[key.strip()] = value
    return values


def fetch_inpi(target: Path, details: dict, user: str, password: str,
               location: str) -> None:
    if not user or not password or not location:
        raise ValueError('Renseigner INPI_FTP_USER, INPI_FTP_PASSWORD et INPI_FTP_HOST dans .env.')
    parsed = urlsplit(location if '://' in location else 'ftp://' + location)
    if parsed.scheme != 'ftp' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('INPI_FTP_HOST doit être un hôte FTP ou une URL ftp://hôte/chemin sans identifiants.')
    remote_path = unquote(parsed.path).lstrip('/')
    if remote_path and Path(remote_path).name != INPI_FILENAME:
        raise ValueError(f'Le chemin FTP doit finir par {INPI_FILENAME}')
    temporary = target.with_name(target.name + '.part')
    temporary.unlink(missing_ok=True)
    try:
        with FTP(timeout=30) as ftp:
            ftp.connect(parsed.hostname, parsed.port or 21)
            ftp.login(user=user, passwd=password)
            ftp.set_pasv(True)
            if not remote_path:
                names = ftp.nlst()
                candidates = [name for name in names if Path(name).name == INPI_FILENAME]
                if len(candidates) != 1:
                    raise ValueError(f'Archive {INPI_FILENAME} absente ou ambiguë sur le FTP INPI.')
                remote_path = candidates[0]
            with temporary.open('wb') as output:
                ftp.retrbinary(f'RETR {remote_path}', output.write)
        verify(temporary, details)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def fetch_bodacc(target: Path, details: dict, period: str) -> None:
    start, end = BODACC_RANGES[period]
    temporary = target.with_name(target.name + '.part.csv.gz')
    temporary.unlink(missing_ok=True)
    try:
        extract_bodacc_collective_extract(start, end, temporary)
        verify(temporary, details)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
        temporary.with_suffix(temporary.suffix + '.json').unlink(missing_ok=True)


def run(args: argparse.Namespace) -> None:
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    args.directory.mkdir(parents=True, exist_ok=True)
    for filename, details in manifest.items():
        group = ('inpi' if filename == INPI_FILENAME else
                 'sirene' if filename == SIRENE_FILENAME else 'bodacc')
        if args.only not in ('all', group):
            continue
        target = args.directory / filename
        if matches(target, details):
            print(f'Déjà présent : {filename}', flush=True)
            continue
        if target.exists():
            raise ValueError(f'Fichier local différent, à déplacer avant téléchargement : {target}')
        print(f'Téléchargement : {filename}', flush=True)
        if group == 'inpi':
            fetch_inpi(target, details, args.inpi_user, args.inpi_password, args.inpi_host)
        elif group == 'sirene':
            fetch_sirene(target, details)
        else:
            period = filename.removeprefix('bodacc_collective_').removesuffix('.csv.gz')
            fetch_bodacc(target, details, period)
        print(f'Vérifié : {filename}', flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=DESTINATION)
    parser.add_argument('--only', choices=('all', 'inpi', 'sirene', 'bodacc'), default='all')
    parser.add_argument('--env-file', type=Path, default=ROOT / '.env')
    args = parser.parse_args()
    local_env = load_env(args.env_file)
    args.inpi_user = os.environ.get('INPI_FTP_USER', local_env.get('INPI_FTP_USER', ''))
    args.inpi_password = os.environ.get('INPI_FTP_PASSWORD', local_env.get('INPI_FTP_PASSWORD', ''))
    args.inpi_host = os.environ.get('INPI_FTP_HOST', local_env.get('INPI_FTP_HOST', ''))
    run(args)


if __name__ == '__main__':
    main()
