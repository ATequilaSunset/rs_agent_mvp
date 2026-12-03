"""Independent experiment entrypoint (does not start a model server)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from wrj_scripts.run_landmark_roles_experiment import main

if __name__ == "__main__":
    sys.exit(main())
