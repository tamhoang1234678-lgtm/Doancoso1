from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tutor_app.storage import TEMPLATE_FILENAME, Storage


template = ROOT / "assets" / TEMPLATE_FILENAME
Storage(template)
print(f"Prepared empty database template: {template}")
