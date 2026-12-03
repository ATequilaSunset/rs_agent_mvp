#!/usr/bin/env python3
"""Independent Exp8 entry; all preparation and results remain outside this dir."""
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from wrj_scripts.run_exp8_unified import main

if __name__=="__main__":
    sys.exit(main())
