"""
Download Butler - sorting engine entry point.

Run this from anywhere:

    py src/utils/run_download_butler.py
"""

import sys
from pathlib import Path

# This file sits at <project_root>/src/utils/run_download_butler.py,
# so the project root (which must contain src.gui / src.core as
# importable packages) is two levels up.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.core.download_butler import main

if __name__ == "__main__":
    main()
