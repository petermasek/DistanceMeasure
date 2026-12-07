# Pripraví skripty pre Yak balíky (Package Manager) z hlavných pluginov a doplní príkazy do .rhproj.
# Spusti:  python3 priprav_yak.py
# Potom:   rhinocode project build <abs.rhproj> --buildversion X.Y.Z [--buildtarget '8.*']
# Úpravy oproti skriptu pre RunPythonScript:
#   - opätovné spustenie (výber bodu, pravítka) ide cez príkaz pluginu, nie cez cestu k .py
#   - hlavný blok beží vždy (v plugine __name__ nie je "__main__")
#   - ďalšie príkazy = ten istý kód, ktorý najprv nastaví príznak (pravítko na kameru, pravítko 3D)
import json, os, uuid, copy
TU = os.path.dirname(os.path.abspath(__file__))
KORENE = os.path.dirname(TU)

BALIKY = [
    # (zdroj, priečinok, hlavný príkaz, [(príkaz, príznak v sticky, popis)])
    ("distance_measure.py", "DistanceMeasure", "DistanceMeasure", [
        ("CameraRuler", "_pravitko", "Camera ruler – distance between two points as seen in the view"),
        ("Ruler3D", "_pravitko3d", "3D ruler – point on an object to a point on another object, bake to the scene"),
    ]),
    ("meranie_vzdialenosti.py", "MeranieVzdialenosti", "MeranieVzdialenosti", [
        ("Pravitko", "_pravitko", "Pravítko na kameru – vzdialenosť dvoch bodov tak, ako ju vidíš v pohľade"),
        ("Pravitko3D", "_pravitko3d", "Pravítko 3D – bod na objekte k bodu na inom objekte, vloženie do scény"),
    ]),
]
RERUN = """Rhino.RhinoApp.RunScript('! _-RunPythonScript "%s"' % SUBOR, False)"""
MAIN = 'if __name__ == "__main__":'

for zdroj, prie, prikaz, dalsie in BALIKY:
    s = open(os.path.join(KORENE, zdroj), encoding="utf-8").read()
    assert s.count(RERUN) >= 2 and s.count(MAIN) == 1, zdroj
    s = s.replace(RERUN, "Rhino.RhinoApp.RunScript('! _%s', False)" % prikaz)
    open(os.path.join(TU, prie, prikaz + ".py"), "w", encoding="utf-8").write(
        s.replace(MAIN, "if True:  # plugin: príkaz %s" % prikaz))
    p = os.path.join(TU, prie, prie + ".rhproj")
    d = json.load(open(p, encoding="utf-8"))
    for meno, priznak, popis in dalsie:
        open(os.path.join(TU, prie, meno + ".py"), "w", encoding="utf-8").write(
            s.replace(MAIN, 'sc.sticky[STICKY + "%s"] = True   # príkaz %s\nif True:  # plugin: príkaz %s'
                      % (priznak, meno, meno)))
        if not any(c.get("title") == meno for c in d["codes"]):
            c = copy.deepcopy(d["codes"][0])
            c["id"] = str(uuid.uuid4())
            c["title"] = meno
            c["uri"] = meno + ".py"
            c["description"] = popis
            if "box" in c:
                c["box"]["id"] = str(uuid.uuid4())
                c["box"]["imageId"] = str(uuid.uuid4())
            d["codes"].append(c)
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("ok", prie, [c["title"] for c in d["codes"]])
