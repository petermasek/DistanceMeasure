# Vyrobí anglickú verziu pluginu z meranie_vzdialenosti.py (prekladá len texty v reťazcoch).
# Spusti:  python3 preloz_plugin.py   (v priečinku Plugins-rhino/preklad)
import tokenize, io, os, re, sys
TU = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(TU, "..", "meranie_vzdialenosti.py")
DST = os.path.join(TU, "..", "distance_measure.py")

T = {
"Vzdialenost": "Distance",
"pm_vzdialenost_okno": "pm_distance_window",
"/Users/petermasek/_AI/Plugins-rhino/meranie_vzdialenosti.py": "/Users/petermasek/_AI/Plugins-rhino/distance_measure.py",
"RhinoPluginy": "RhinoPlugins",
"MeranieVzdialenosti": "DistanceMeasure",
"meranie_vzdialenosti.py": "distance_measure.py",
"Nepodporovaný typ: %s": "Unsupported type: %s",
"Hrubá": "Coarse", "Stredná": "Medium", "Jemná": "Fine",
"– nevybraté –": "– not set –",
"– zmazané –": "– deleted –",
"objekty": "objects", "objektov": "objects",
" „": " “", " „%s“": " “%s”",
"blok%s  (vrstva %s)": "block%s  (layer %s)",
"teleso/plocha": "solid/surface", "extrúzia": "extrusion", "úsečka": "line", "oblúk": "arc",
"%s%s  (vrstva %s)": "%s%s  (layer %s)",
"Meranie vzdialenosti ": "Distance Measure ",
"Označ objekty v Rhine a pri Skupine 1 stlač „Nastaviť“.": "Select objects in Rhino and press “Set” next to Group 1.",
"Najbližšie / najvzdialenejšie body (3D)": "Nearest / farthest points (3D)",
"V osi X (objekty v zákryte)": "Along X axis (overlapping objects)",
"V osi Y (objekty v zákryte)": "Along Y axis (overlapping objects)",
"V osi Z (objekty v zákryte)": "Along Z axis (overlapping objects)",
"V smere pohľadu kamery (v zákryte)": "Along camera view (overlapping)",
"V smere krivky (v zákryte)": "Along a curve (overlapping)",
"Vyber krivku smeru: označ krivku v Rhine a stlač „Krivka smeru = označená“.": "Pick a direction curve: select a curve in Rhino and press “Direction curve = selected”.",
"Krivka smeru bola zmazaná – vyber novú.": "The direction curve was deleted – pick a new one.",
"Krivka smeru je uzavretá – začiatok a koniec musia byť rôzne.": "The direction curve is closed – its start and end must differ.",
"v osi %s": "along the %s axis",
"Nie je aktívny žiadny pohľad.": "No active viewport.",
"v smere pohľadu %s": "along the %s view",
"v smere krivky": "along the curve",
"Najkratšia vzdialenosť": "Shortest distance",
"Najdlhšia vzdialenosť": "Longest distance",
"Zobraziť v scéne (a vkladať) túto vzdialenosť": "Show (and bake) this distance in the scene",
"Krivka → teleso: body na krivke": "Curve → solid: points on curve",
"Jedna skupina = len krivky, druhá = telesá / plochy / meshe.\n": "One group = curves only, the other = solids / surfaces / meshes.\n",
"Na krivke sa urobí zadaný počet bodov a zmeria sa ich vzdialenosť k najbližšej ploche.\n": "The given number of points is placed on the curve and each is measured to the nearest surface.\n",
"Najdlhšia = bod krivky najďalej od najbližšej plochy.": "Longest = the curve point farthest from its nearest surface.",
" v osi X": " along X", " v osi Y": " along Y", " v osi Z": " along Z",
" v pohľade": " in view", " v smere krivky": " along curve",
"Označ krivku v Rhine a stlač „Krivka smeru = označená“.": "Select a curve in Rhino and press “Direction curve = selected”.",
"– nevybraná –": "– not set –",
"Najprv označ v Rhine jednu krivku (smer od jej začiatku po koniec), potom stlač tlačidlo.": "First select one curve in Rhino (direction from its start to its end), then press the button.",
"Táto krivka je v skupine merania – na smer použi inú krivku.": "This curve is in a measured group – use another curve for the direction.",
"Krivka smeru vybraná.": "Direction curve set.",
"– zmazaná –": "– deleted –",
"  (smer: začiatok → koniec)": "  (direction: start → end)",
"Krivka smeru = označená": "Direction curve = selected",
"Zrušiť bod – merať celú skupinu": "Clear point – measure the whole group",
"Zvýrazniť merané objekty farbou skupiny (1 oranžová, 2 tyrkysová)": "Highlight measured objects in group colour (1 orange, 2 teal)",
"Bod nie je vybraný – meria sa celá skupina %d": "No point picked – measuring the whole group %d",
"Bod vybraný na: ": "Point picked on: ",
"Objekty zo skupiny boli zmazané – vyber znova.": "Objects of a group were deleted – set the group again.",
"Počítam…": "Computing…",
"„Body na krivke“: jedna skupina musí mať len krivky a druhá len telesá, ": "“Points on curve”: one group must contain only curves and the other only solids, ",
"plochy alebo meshe.": "surfaces or meshes.",
"najbližšia plocha": "nearest surface",
"projekcia ": "projection ",
"Krivka nie je v zákryte s telesom %s – pri pohľade v tomto smere sa musia prekrývať.": "The curve does not overlap the solid %s – they must overlap when viewed in this direction.",
"Body:  ": "Points:  ",
"mimo zákrytu": "no overlap",
"Hotovo.  Krivka (skupina %d) → %s: %d bodov, najďalej %s.%s": "Done.  Curve (group %d) → %s: %d points, farthest %s.%s",
"  %d bod(y) mimo zákrytu.": "  %d point(s) without overlap.",
"Hotovo.  Rozdiel bodov B1 a B2 %s.": "Done.  Difference of points B1 and B2 %s.",
"Objekty nie sú v zákryte %s – pri pohľade v tomto smere sa musia prekrývať.": "The objects do not overlap %s – they must overlap when viewed in this direction.",
"Hotovo.  Merané %s, len kde sú objekty v zákryte.": "Done.  Measured %s, only where the objects overlap.",
"bod %d": "point %d",
"objekt %d": "object %d",
"%d. objekt skupiny %d": "object %d of group %d",
"  Vzdialenosť medzi bodmi B1 a B2.": "  Distance between points B1 and B2.",
"  Objekty sa pretínajú.": "  The objects intersect.",
"  Bod leží na objekte druhej skupiny.": "  The point lies on an object of the other group.",
"  Pretína sa %s a %s.": "  %s and %s intersect.",
"  %s je vo vnútri: %s (meria sa k stene).": "  %s is inside: %s (measured to the wall).",
"  Najbližšie: %s a %s.": "  Nearest: %s and %s.",
"  Meria sa od bodu %s ku skupine %s.": "  Measuring from point %s to group %s.",
"Chyba: %s": "Error: %s",
"Automaticky prepočítať po presune": "Recompute automatically after moving",
"Objekt sa zmenil – klikni Prepočítať.": "An object changed – click Recompute.",
"Prepočítané po presune.": "Recomputed after move.",
"Hotovo.": "Done.", "Hotovo": "Done",
"Vysvietiť plochy": "Colour surfaces",
"Plynulá škála v norme": "Smooth gradient within range",
"Zobraziť hrany": "Show edges",
"Hraničné krivky na:": "Boundary curves on:",
"skupine 1": "group 1", "skupine 2": "group 2", "oboch skupinách": "both groups",
"Hraničné krivky sa robia z vysvietenia – zapni „Vysvietiť plochy“.": "Boundary curves come from the surface colouring – turn on “Colour surfaces”.",
"Počítam hraničné krivky…": "Computing boundary curves…",
"skupina 1": "group 1", "skupina 2": "group 2", "obe skupiny": "both groups",
"Vložiť hraničné krivky": "Bake boundary curves",
"hranica %s %s (skupina %d)": "boundary %s %s (group %d)",
"Vložené %d hraničné krivky do vrstvy „%s“ (%s).": "Baked %d boundary curve(s) to layer “%s” (%s).",
"Na zvolenej skupine nie je žiadna hranica – Min a Max sú mimo rozsahu vzdialeností na plochách.": "No boundary on the chosen group – Min and Max are outside the range of distances on the surfaces.",
"Vložiť krivky": "Bake curves",
"Vysvietiť sa dajú len plochy, telesá a meshe.": "Only surfaces, solids and meshes can be coloured.",
"Na plochách: %s – %s": "On surfaces: %s – %s",
"Najprv označ objekty v Rhine (klikni na ne), potom stlač „%s“.": "First select objects in Rhino (click them), then press “%s”.",
"Nastaviť": "Set",
"Označené objekty už sú v skupine %d.": "The selected objects are already in group %d.",
"Tieto objekty sú už v skupine %d – označ iné.": "These objects are already in group %d – select others.",
"  (%d objekt(y) už boli v skupine %d, vynechané)": "  (%d object(s) were already in group %d, skipped)",
"  (%d nepodporovaný objekt vynechaný)": "  (%d unsupported object(s) skipped)",
"Skupina %d hotová. Teraz označ objekty pre skupinu %d a stlač jej tlačidlo.": "Group %d set. Now select objects for group %d and press its button.",
"Skupina %d vyčistená. Označ objekty a stlač „Nastaviť“.": "Group %d cleared. Select objects and press “Set”.",
"Najprv vyber skupinu %d, potom na nej bod.": "Set group %d first, then pick a point on it.",
"Bod na objekte zo skupiny %d (Enter = celá skupina)": "Point on an object of group %d (Enter = whole group)",
"Bod %d zrušený – meria sa celá skupina %d.": "Point %d cleared – measuring the whole group %d.",
"Bod nie je na objekte zo skupiny %d – skús znova.": "The point is not on an object of group %d – try again.",
"Najprv ukonči bežiaci príkaz (Esc).": "Finish the running command first (Esc).",
"Klikni na bod na objekte zo skupiny %d (Enter = celá skupina).": "Click a point on an object of group %d (Enter = whole group).",
"Vložiť vzdialenosti": "Bake distances",
"najkratšia": "shortest", "najdlhšia": "longest",
"bod %d %s": "point %d %s",
"Vložené do vrstvy „%s“.": "Baked to layer “%s”.",
"Skupina %d = objekty, ktoré máš práve označené v Rhine (nahradí doterajšie)": "Group %d = the objects currently selected in Rhino (replaces the current ones)",
"Vybrať bod na objekte zo skupiny %d (meria sa od bodu namiesto celej skupiny)": "Pick a point on an object of group %d (measures from the point instead of the whole group)",
"Pridať označené objekty do skupiny %d (k tým, čo už v nej sú)": "Add the selected objects to group %d (keeps the ones already there)",
"Vyčistiť skupinu %d": "Clear group %d",
"Skupina %d": "Group %d",
"Počet bodov:": "Points:",
"Spôsob merania": "Measuring mode",
"Výsledok": "Result",
"príliš blízko  (< min)": "too close  (< min)",
"v norme": "within range",
"príliš ďaleko  (> max)": "too far  (> max)",
"Vysvietenie plôch": "Surface colouring",
"Prepočítať po presune": "Recompute after move",
"Zvýrazniť farbou skupiny": "Highlight in group colour",
"Merané objekty: skupina 1 oranžovou, skupina 2 tyrkysovou (nie žltou ako výber)": "Measured objects: group 1 orange, group 2 teal (not yellow like a selection)",
"Prepočítať": "Recompute",
"Vložiť do scény": "Bake to scene",
"Zavrieť": "Close",
"Bod": "Point",
"Objekty": "Objects",
"Hustota:": "Density:",
"Pravítko na kameru – prvý bod": "Camera ruler – first point",
"Pravítko na kameru – druhý bod": "Camera ruler – second point",
"Pravítko na kameru: %s  (v 3D: %s)": "Camera ruler: %s  (in 3D: %s)",
"Pravítko: %s – klikni alebo Enter = koniec": "Ruler: %s – click or Enter = done",
"Pravítko": "Ruler",
"Pravítko na kameru – prvý bod (Enter = koniec)": "Camera ruler – first point (Enter = done)",
"Na kameru": "Camera",
"3D medzi bodmi": "3D point to point",
"Pravítko 3D – bod na objekte ↔ bod na inom objekte; voľba Vložiť ich zapečie do scény": "3D ruler – point on an object ↔ point on another object; the Bake option adds them to the scene",
"Pravítko:": "Ruler:",
"Pravítko 3D – vložiť": "3D ruler – bake",
"pravítko %s": "ruler %s",
"Pravítko 3D – prvý bod (Enter = koniec)": "3D ruler – first point (Enter = done)",
"Vlozit": "Bake",
"Pravítko 3D: vložené do vrstvy „%s“: %d": "3D ruler: baked to layer “%s”: %d",
"Pravítko 3D – druhý bod": "3D ruler – second point",
"Pravítko 3D: %s": "3D ruler: %s",
"Pravítko na kameru – vzdialenosť dvoch bodov tak, ako ju vidíš v pohľade (nie v 3D)": "Camera ruler – distance between two points as you see it in the view (not in 3D)",
}
# rovnaký text, ale iný význam podľa riadku (popis typu vs. interný kľúč)
T_POPIS = {"krivka": "curve", "bod": "point", "plocha": "surface"}

src = open(SRC, encoding="utf-8").read()
lines = src.split("\n")
popis_start = next(i for i, l in enumerate(lines) if l.startswith("def popis(")) + 1
popis_end = next(i for i, l in enumerate(lines) if i > popis_start and l.startswith("def ")) + 1

def lit(v):
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'

toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
repl = []   # (row, col_start, col_end, text)
pouzite = set()
for t in toks:
    if t.type != tokenize.STRING or t.string.startswith(('"""', "'''", 'f', 'r', 'b')):
        continue
    if t.start[0] != t.end[0]:
        continue
    try:
        v = eval(t.string)
    except Exception:
        continue
    new = None
    if popis_start <= t.start[0] <= popis_end and v in T_POPIS:
        new = T_POPIS[v]
    elif v in T:
        new = T[v]
    if new is not None:
        pouzite.add(v)
        repl.append((t.start[0], t.start[1], t.end[1], lit(new)))

for row, a, b, txt in sorted(repl, reverse=True):
    L = lines[row - 1]
    lines[row - 1] = L[:a] + txt + L[b:]
out = "\n".join(lines)
out = out.replace("# Meranie vzdialenosti v1.2 – Peter Mašek\n# © 2026 Peter Mašek – nešíriť a neupravovať bez súhlasu autora.\n# Meranie vzdialenosti medzi dvoma objektmi – okno s tlačidlami a tabuľkou.\n# Najkratšia aj najdlhšia vzdialenosť (plocha, teleso, mesh, krivka, bod).",
                  "# Distance Measure v1.2 – Peter Mašek\n# © 2026 Peter Mašek – do not distribute or modify without the author's permission.\n# Measures the distance between two groups of objects – window with buttons and results.\n# Shortest and longest distance (surface, solid, mesh, curve, point, block).\n# (Code comments are in Slovak.)")
# v angličtine desatinná bodka
out = out.replace('return ("%.3f %s" % (d, unit)).replace(".", ",")', 'return "%.3f %s" % (d, unit)')
out = out.replace('return ("%.1f %%" % (100.0 * x / spolu)).replace(".", ",")', 'return ("%.1f %%" % (100.0 * x / spolu))')
out = out.replace('return "0" if t in ("-0", "") else t.replace(".", ",")', 'return "0" if t in ("-0", "") else t')
open(DST, "w", encoding="utf-8").write(out)

nepouzite = [k for k in T if k not in pouzite]
print("hotovo:", len(repl), "náhrad; nepoužité kľúče:", nepouzite)
# zvyšné slovenské texty (kontrola)
zv = set()
for t in tokenize.generate_tokens(io.StringIO(out).readline):
    if t.type == tokenize.STRING and not t.string.startswith('"""') and re.search(r"[áäčďéíĺľňóôŕšťúýž]", t.string, re.I):
        zv.add((t.start[0], t.string))
for z in sorted(zv):
    print("  zostalo:", z)
