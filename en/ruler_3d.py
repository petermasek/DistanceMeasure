#! python 3
# 3D ruler – launcher (command Ruler3D). Runs the 3D ruler from distance_measure.py.
# © 2026 Peter Mašek
import os
import runpy
import scriptcontext as sc

sc.sticky["pm_distance_window_pravitko3d"] = True
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "distance_measure.py"), run_name="__main__")
