#!/usr/bin/env python3
"""Exécute le notebook de bout en bout avec le noyau Python du projet."""

from __future__ import annotations

from pathlib import Path

import nbformat
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / 'notebooks/defaillance.ipynb'


def main() -> None:
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    executed = NotebookClient(
        notebook, timeout=600, kernel_name='python3',
        resources={'metadata': {'path': str(ROOT)}},
    ).execute()
    nbformat.write(executed, NOTEBOOK)
    print(f'Notebook exécuté : {NOTEBOOK}')


if __name__ == '__main__':
    main()
