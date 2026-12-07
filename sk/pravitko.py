#! python 3
# Pravítko na kameru – spúšťač (príkaz Pravitko). Spustí pravítko z meranie_vzdialenosti.py.
# © 2026 Peter Mašek
import os
import runpy
import scriptcontext as sc

sc.sticky["pm_vzdialenost_okno_pravitko"] = True
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "meranie_vzdialenosti.py"), run_name="__main__")
