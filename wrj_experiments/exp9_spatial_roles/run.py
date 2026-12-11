#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from wrj_scripts.run_exp9_spatial import main

if __name__=="__main__":sys.exit(main())
