"""
Download Butler - Config GUI entry point.

Run this from anywhere:

    py src/utils/run_config_gui.py
"""

import sys
from pathlib import Path

# This file sits at <project_root>/src/utils/run_config_gui.py, so
# the project root (which must contain src.gui / src.core as
# importable packages) is two levels up.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.gui.config_gui import ConfigGUI

if __name__ == "__main__":
    app = ConfigGUI()
    app.mainloop()
