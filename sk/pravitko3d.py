#! python 3
# Pravítko 3D – spúšťač (príkaz Pravitko3D). Spustí 3D pravítko z meranie_vzdialenosti.py.
# © 2026 Peter Mašek
import os
import runpy
import scriptcontext as sc

sc.sticky["pm_vzdialenost_okno_pravitko3d"] = True
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "meranie_vzdialenosti.py"), run_name="__main__")
