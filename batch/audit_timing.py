"""Commande du projet ; logique dans src/."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from audit_timing import main


if __name__ == '__main__':
    main()
