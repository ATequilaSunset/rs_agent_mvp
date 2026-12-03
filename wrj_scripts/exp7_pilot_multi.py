"""Pilot entrypoint: consume an actual upstream spatial_v2 graph, never GT.

Use --sample-id to select the desired Pilot questions. The unified runner
handles single/multi-landmark and full-graph routing with the same protocol.
"""
import sys

if __package__:
    from .run_landmark_roles_experiment import main
else:
    from run_landmark_roles_experiment import main

if __name__ == "__main__":
    sys.exit(main())
