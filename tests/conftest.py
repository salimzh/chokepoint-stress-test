"""Let the tests import the project's modules from src/ (e.g. `import model`)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
