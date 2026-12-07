#! python 3
# Distance Measure v1.2 – Peter Mašek
# © 2026 Peter Mašek – do not distribute or modify without the author's permission.
# Measures the distance between two groups of objects – window with buttons and results.
# Shortest and longest distance (surface, solid, mesh, curve, point, block).
# (Code comments are in Slovak.)
import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc
import System
import Eto.Forms as forms
import Eto.Drawing as drawing

LAYER = "Distance"
C_MIN = System.Drawing.Color.FromArgb(230, 40, 120)   # ružová
C_MAX = System.Drawing.Color.FromArgb(40, 120, 230)   # modrá
C_BOD = System.Drawing.Color.FromArgb(30, 170, 60)    # zelená – vybrané body (ako krúžok v okne)
C_SK = [System.Drawing.Color.FromArgb(255, 140, 0),    # skupina 1 – oranžová
        System.Drawing.Color.FromArgb(0, 180, 200)]    # skupina 2 – tyrkysová
STICKY = "pm_distance_window"
import os
try:
    SUBOR = __file__
except NameError:
    SUBOR = ""
if not SUBOR or not os.path.isfile(SUBOR):
    for _p in ("/Users/petermasek/_AI/Plugins-rhino/distance_measure.py",
               os.path.join(os.path.expanduser("~"), "RhinoPlugins", "DistanceMeasure", "distance_measure.py")):
        if os.path.isfile(_p):
            SUBOR = _p
            break
VERZIA = "1.2"


# ---------------------------------------------------------------- geometria
def to_geom(g):
    """Zjednotí typy: extrúzie/plochy/SubD -> Brep, bod -> Point3d."""
    if isinstance(g, rg.Extrusion):
        return g.ToBrep()
    if isinstance(g, rg.Surface):
        return rg.Brep.CreateFromSurface(g)
    if isinstance(g, rg.Point):
        return g.Location
    if isinstance(g, rg.SubD):
        return g.ToBrep(rg.SubDToBrepOptions.Default)
    return g


# ----- bloky: geometria bloku (aj vnorených) v polohe bloku
_casti_cache = {}


def _rozbal_blok(o, xf, out, hlbka=0):
    idef = o.InstanceDefinition
    if idef is None or hlbka > 30:
        return
    xf2 = xf * o.InstanceXform
    for p in idef.GetObjects():
        if isinstance(p, Rhino.DocObjects.InstanceObject):
            _rozbal_blok(p, xf2, out, hlbka + 1)
            continue
        g = p.Geometry
        if g is None:
            continue
        if isinstance(g, (rg.Extrusion, rg.Surface, rg.SubD)):
            g = to_geom(g)
        else:
            g = g.Duplicate()
        if g is not None and g.Transform(xf2):
            out.append(g)


def _podpis_bloku(o, hlbka=0):
    idef = o.InstanceDefinition
    if idef is None or hlbka > 30:
        return ()
    sig = [idef.Index]
    for p in idef.GetObjects():
        sig.append(p.RuntimeSerialNumber)
        if isinstance(p, Rhino.DocObjects.InstanceObject):
            sig.append(_podpis_bloku(p, hlbka + 1))
    return tuple(sig)


def je_blok(o):
    return isinstance(o, Rhino.DocObjects.InstanceObject)


def casti(o):
    """Geometrie, ktoré sa merajú za objekt. Bežný objekt = [jeho geometria].
    Blok sa rozbalí (aj vnorené bloky): telesá/plochy sa spoja do jedného brepu,
    meshe do jedného meshu, krivky a body zostanú samostatne."""
    if not je_blok(o):
        return [o.Geometry]
    k = (str(o.Id), o.RuntimeSerialNumber, _podpis_bloku(o))
    if k in _casti_cache:
        return _casti_cache[k]
    raw = []
    _rozbal_blok(o, rg.Transform.Identity, raw)
    breps = [g for g in raw if isinstance(g, rg.Brep)]
    meshe = [g for g in raw if isinstance(g, rg.Mesh)]
    out = []
    if breps:
        b = breps[0].DuplicateBrep()
        for x in breps[1:]:
            b.Append(x)
        out.append(b)
    if meshe:
        m = rg.Mesh()
        for x in meshe:
            m.Append(x)
        out.append(m)
    out += [g for g in raw if isinstance(g, rg.Curve)]
    out += [g for g in raw if isinstance(g, rg.Point)]
    if len(_casti_cache) > 50:
        _casti_cache.clear()
    _casti_cache[k] = out
    return out


def hlavna_cast(o):
    """Jedna geometria za objekt (pre vysvietenie): pri bloku spojené telesá, inak mesh, inak 1. krivka."""
    c = casti(o)
    return c[0] if c else None


def bbox_objektu(o):
    bb = rg.BoundingBox.Empty
    for g in casti(o):
        bb.Union(g.GetBoundingBox(False))
    return bb


def bbox(g):
    if isinstance(g, rg.Point3d):
        return rg.BoundingBox(g, g)
    return g.GetBoundingBox(True)


def closest(g, pt):
    if isinstance(g, rg.Point3d):
        return g
    if isinstance(g, rg.Curve):
        ok, t = g.ClosestPoint(pt)
        return g.PointAt(t)
    if isinstance(g, (rg.Brep, rg.Mesh)):
        return g.ClosestPoint(pt)
    raise TypeError("Unsupported type: %s" % type(g).__name__)


# ----- vzorkovanie s parametrami (kvôli dopresneniu)
# vzorka = (druh, index, u, v, du, dv)
def param_samples(g, n=40):
    out = []
    if isinstance(g, rg.Point3d):
        out.append(("p", 0, 0.0, 0.0, 0.0, 0.0))
    elif isinstance(g, rg.Curve):
        d = g.Domain
        for i in range(n * 10 + 1):
            out.append(("c", 0, d.ParameterAt(i / (n * 10.0)), 0.0, d.Length / (n * 10.0), 0.0))
    elif isinstance(g, rg.Brep):
        # pri polysurfaces s veľa plochami zriedime mriežku, aby počet bodov ostal rozumný
        nf = max(6, min(n, int((12000.0 / max(g.Faces.Count, 1)) ** 0.5)))
        ne = max(8, min(n * 3, int(6000.0 / max(g.Edges.Count, 1))))
        for fi, f in enumerate(g.Faces):
            du, dv = f.Domain(0), f.Domain(1)
            for i in range(nf + 1):
                for j in range(nf + 1):
                    u, v = du.ParameterAt(i / float(nf)), dv.ParameterAt(j / float(nf))
                    if f.IsPointOnFace(u, v) != rg.PointFaceRelation.Exterior:
                        out.append(("f", fi, u, v, du.Length / nf, dv.Length / nf))
        for ei, e in enumerate(g.Edges):
            d = e.Domain
            for i in range(ne + 1):
                out.append(("e", ei, d.ParameterAt(i / float(ne)), 0.0, d.Length / float(ne), 0.0))
    elif isinstance(g, rg.Mesh):
        for i in range(g.Vertices.Count):
            out.append(("v", i, 0.0, 0.0, 0.0, 0.0))
    return out


def eval_param(g, s):
    k, i, u, v = s[0], s[1], s[2], s[3]
    if k == "p":
        return g
    if k == "c":
        return g.PointAt(min(max(u, g.Domain.Min), g.Domain.Max))
    if k == "e":
        e = g.Edges[i]
        return e.PointAt(min(max(u, e.Domain.Min), e.Domain.Max))
    if k == "f":
        f = g.Faces[i]
        du, dv = f.Domain(0), f.Domain(1)
        if not (du.Min <= u <= du.Max and dv.Min <= v <= dv.Max):
            return None
        if f.IsPointOnFace(u, v) == rg.PointFaceRelation.Exterior:
            return None
        return f.PointAt(u, v)
    if k == "v":
        return rg.Point3d(g.Vertices[i])
    return None


def neighbors(s, h):
    k, i, u, v, du, dv = s
    if k in ("c", "e"):
        for a in (-1, 1):
            yield (k, i, u + a * h * du, v, du, dv)
    elif k == "f":
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                if a or b:
                    yield (k, i, u + a * h * du, v + b * h * dv, du, dv)


# ----- najkratšia
def _samples_pts(g, diag):
    if isinstance(g, rg.Point3d):
        return [g]
    if isinstance(g, rg.Curve):
        return [g.PointAt(t) for t in g.DivideByCount(400, True)] or [g.PointAtStart]
    pts = []
    if isinstance(g, rg.Brep):
        mp = rg.MeshingParameters.Default
        mp.MaximumEdgeLength = diag / 60.0
        for m in rg.Mesh.CreateFromBrep(g, mp) or []:
            pts.extend(rg.Point3d(v) for v in m.Vertices)
        pts.extend(eval_param(g, s) for s in param_samples(g, 30))
    elif isinstance(g, rg.Mesh):
        # veľké meshe: na štart stačí podmnožina vrcholov, výsledok sa dopresní na celom meshi
        vs = g.Vertices.ToPoint3dArray()
        krok = max(1, len(vs) // 4000)
        pts.extend(vs[i] for i in range(0, len(vs), krok))
    return [p for p in pts if p is not None]


def _as_mesh(g):
    if isinstance(g, rg.Mesh):
        return g
    if isinstance(g, rg.Brep):
        m = rg.Mesh()
        for x in rg.Mesh.CreateFromBrep(g, rg.MeshingParameters.Default) or []:
            m.Append(x)
        return m
    return None


def _intersects(a, b, tol):
    try:
        I = rg.Intersect.Intersection
        if isinstance(a, rg.Brep) and isinstance(b, rg.Brep):
            ok, c, p = I.BrepBrep(a, b, tol)
            return ok and (len(c) > 0 or len(p) > 0)
        if isinstance(a, rg.Curve) and isinstance(b, rg.Brep):
            ok, c, p = I.CurveBrep(a, b, tol)
            return ok and (len(c) > 0 or len(p) > 0)
        if isinstance(a, rg.Brep) and isinstance(b, rg.Curve):
            return _intersects(b, a, tol)
        # meshe (aj mesh + plocha/teleso)
        if isinstance(a, rg.Mesh) or isinstance(b, rg.Mesh):
            if isinstance(a, rg.Curve) or isinstance(b, rg.Curve):
                crv, m = (a, b) if isinstance(a, rg.Curve) else (b, a)
                m = _as_mesh(m)
                ok, pl = crv.TryGetPolyline()
                pc = rg.PolylineCurve(pl) if ok else crv.ToPolyline(tol, 0.1, 0.0, 0.0)
                if m is None or pc is None:
                    return False
                pts, fids = I.MeshPolyline(m, pc)
                return pts is not None and len(pts) > 0
            ma, mb = _as_mesh(a), _as_mesh(b)
            if ma is None or mb is None:
                return False
            lines = I.MeshMeshFast(ma, mb)
            return lines is not None and len(lines) > 0
    except Exception:
        pass
    return False


def vnutri(a, b, tol=0.001):
    """0 = nie, 1 = objekt 1 je vo vnútri objektu 2, 2 = objekt 2 je vo vnútri objektu 1."""
    a, b = to_geom(a), to_geom(b)

    def bod(g):
        if isinstance(g, rg.Point3d):
            return g
        if isinstance(g, rg.Curve):
            return g.PointAtStart
        if isinstance(g, rg.Brep):
            return g.Vertices[0].Location if g.Vertices.Count else g.Faces[0].PointAt(
                g.Faces[0].Domain(0).Mid, g.Faces[0].Domain(1).Mid)
        if isinstance(g, rg.Mesh):
            return rg.Point3d(g.Vertices[0])
        return None

    def je_v(pt, g):
        if pt is None:
            return False
        if isinstance(g, rg.Brep) and g.IsSolid:
            return g.IsPointInside(pt, tol, True)
        if isinstance(g, rg.Mesh) and g.IsClosed:
            return g.IsPointInside(pt, tol, True)
        return False

    if je_v(bod(a), b):
        return 1
    if je_v(bod(b), a):
        return 2
    return 0


def shortest(a, b, tol=0.001):
    """(vzdialenosť, bod_na_A, bod_na_B)"""
    a, b = to_geom(a), to_geom(b)
    if isinstance(a, rg.Point3d):          # bod -> objekt: najbližší bod je presný
        q = closest(b, a)
        return a.DistanceTo(q), a, q
    if isinstance(b, rg.Point3d):
        q = closest(a, b)
        return q.DistanceTo(b), q, b
    if isinstance(a, rg.Curve) and isinstance(b, rg.Curve):
        ok, pa, pb = a.ClosestPoints(b)
        if ok:
            return pa.DistanceTo(pb), pa, pb
    bb = bbox(a); bb.Union(bbox(b))
    diag = max(bb.Diagonal.Length, 1e-6)

    def refine(src, dst, p):
        q = closest(dst, p); d = p.DistanceTo(q)
        for _ in range(60):
            p2 = closest(src, q); q2 = closest(dst, p2); d2 = p2.DistanceTo(q2)
            if d2 >= d - 1e-9:
                break
            p, q, d = p2, q2, d2
        return d, p, q

    best = None
    for src, dst, flip in ((a, b, False), (b, a, True)):
        cands = sorted(((p.DistanceTo(closest(dst, p)), p) for p in _samples_pts(src, diag)),
                       key=lambda c: c[0])
        for _, p in cands[:25]:
            d, ps, pd = refine(src, dst, p)
            pa, pb = (pd, ps) if flip else (ps, pd)
            if best is None or d < best[0]:
                best = (d, pa, pb)
    if best[0] > tol and _intersects(a, b, tol):
        return 0.0, best[1], best[1]
    return best


# ----- najdlhšia
def longest(a, b):
    """(vzdialenosť, bod_na_A, bod_na_B) – dvojica najvzdialenejších bodov."""
    a, b = to_geom(a), to_geom(b)

    def body(g):
        if isinstance(g, rg.Mesh):  # rýchla cesta pre meshe – priamo vrcholy
            return [(("v", i, 0.0, 0.0, 0.0, 0.0), (p.X, p.Y, p.Z))
                    for i, p in enumerate(g.Vertices.ToPoint3dArray())]
        out = []
        for s in param_samples(g):
            p = eval_param(g, s)
            if p is not None:
                out.append((s, (p.X, p.Y, p.Z)))
        return out

    SA_full, SB_full = body(a), body(b)
    # na hľadanie stačí podmnožina, na konci overíme na všetkých bodoch
    SA = SA_full[::max(1, len(SA_full) // 15000)]
    SB = SB_full[::max(1, len(SB_full) // 15000)]

    def far(p, S):
        px, py, pz = p
        best, bd = None, -1.0
        for s, q in S:
            d = (q[0] - px) ** 2 + (q[1] - py) ** 2 + (q[2] - pz) ** 2
            if d > bd:
                bd, best = d, (s, q)
        return best, bd

    # semienka: body A najďalej od stredu B (a naopak)
    cb = bbox(b).Center; ca = bbox(a).Center
    seeds = sorted(SA, key=lambda x: -((x[1][0] - cb.X) ** 2 + (x[1][1] - cb.Y) ** 2 + (x[1][2] - cb.Z) ** 2))[:12]
    seedsB = sorted(SB, key=lambda x: -((x[1][0] - ca.X) ** 2 + (x[1][1] - ca.Y) ** 2 + (x[1][2] - ca.Z) ** 2))[:12]

    best = None  # (d2, sa, sb)
    for start, from_a in [(x, True) for x in seeds] + [(x, False) for x in seedsB]:
        cur = start
        if from_a:
            sa = cur; (sb, d) = far(sa[1], SB)
        else:
            sb = cur; (sa, d) = far(sb[1], SA)
        for _ in range(20):
            sa2, _d = far(sb[1], SA)
            sb2, d2 = far(sa2[1], SB)
            if d2 <= d + 1e-12:
                break
            sa, sb, d = sa2, sb2, d2
        if best is None or d > best[0]:
            best = (d, sa, sb)

    # overenie na všetkých bodoch (ak sme hľadali na podmnožine)
    d, sa, sb = best
    if len(SA) < len(SA_full) or len(SB) < len(SB_full):
        for _ in range(20):
            sa2, _d = far(sb[1], SA_full)
            sb2, d2 = far(sa2[1], SB_full)
            if d2 <= d + 1e-12:
                break
            sa, sb, d = sa2, sb2, d2
    best = (d, sa[0], sb[0])

    # dopresnenie na skutočnej geometrii (hill-climb v parametroch)
    _, sa, sb = best
    pa, pb = eval_param(a, sa), eval_param(b, sb)
    d = pa.DistanceTo(pb)
    h = 1.0
    while h > 1e-4:
        improved = False
        for ns in neighbors(sa, h):
            p = eval_param(a, ns)
            if p is not None and p.DistanceTo(pb) > d + 1e-12:
                sa, pa, d, improved = ns, p, p.DistanceTo(pb), True
        for ns in neighbors(sb, h):
            p = eval_param(b, ns)
            if p is not None and p.DistanceTo(pa) > d + 1e-12:
                sb, pb, d, improved = ns, p, p.DistanceTo(pa), True
        if not improved:
            h *= 0.5
    return d, pa, pb



# ---------------------------------------------------------------- vysvietenie (analýza vzdialenosti)
FARBA_BLIZKO = System.Drawing.Color.FromArgb(220, 40, 40)    # pod minimom
FARBA_NORMA = System.Drawing.Color.FromArgb(40, 190, 70)     # v norme
FARBA_DALEKO = System.Drawing.Color.FromArgb(40, 90, 230)    # nad maximom
HUSTOTY = [("Coarse", 60), ("Medium", 120), ("Fine", 250)]


_REDUKCIE = {}   # (počet vrcholov, počet plôch, cieľ) -> (indexy, ref. body, zjednodušený mesh)


def _afinna(p, q):
    """Afinná transformácia, ktorá zobrazí 4 body p na 4 body q (alebo None)."""
    def baza(b):
        t = rg.Transform.Identity
        for r, v in enumerate((b[1] - b[0], b[2] - b[0], b[3] - b[0])):
            t[0, r], t[1, r], t[2, r] = v.X, v.Y, v.Z
        t[0, 3], t[1, 3], t[2, 3] = b[0].X, b[0].Y, b[0].Z
        return t
    ok, inv = baza(p).TryGetInverse()
    return baza(q) * inv if ok else None


def _vyber_ref(vs):
    """4 navzájom vzdialené, nekoplanárne vrcholy + 16 kontrolných."""
    n = len(vs)
    i0 = 0
    i1 = max(range(n), key=lambda i: vs[i].DistanceToSquared(vs[i0]))
    ln = rg.Line(vs[i0], vs[i1])
    i2 = max(range(n), key=lambda i: ln.DistanceTo(vs[i], False))
    pl = rg.Plane(vs[i0], vs[i1], vs[i2])
    i3 = max(range(n), key=lambda i: abs(pl.DistanceTo(vs[i])))
    kontrola = [int(k * (n - 1) / 15.0) for k in range(16)]
    return [i0, i1, i2, i3], kontrola


def _zjednodus(g, ciel):
    """Zjednodušená kópia meshu g, s cache – pri presune/otočení/mierke sa len transformuje."""
    key = (g.Vertices.Count, g.Faces.Count, ciel)
    vs = g.Vertices.ToPoint3dArray()
    tol = max(g.GetBoundingBox(False).Diagonal.Length * 1e-6, 1e-9)
    zoznam = _REDUKCIE.setdefault(key, [])
    for ref, kontrola, ref_body, kontr_body, m in zoznam:
        x = _afinna(ref_body, [vs[i] for i in ref])
        if x is None:
            continue
        if all((x * kb).DistanceTo(vs[i]) < tol for kb, i in zip(kontr_body, kontrola)):
            m2 = m.DuplicateMesh()
            m2.Transform(x)
            return m2
    m = g.DuplicateMesh()
    try:
        m.Reduce(ciel, True, 5, False)
    except Exception:
        pass
    ref, kontrola = _vyber_ref(vs)
    zoznam.append((ref, kontrola, [vs[i] for i in ref], [vs[i] for i in kontrola], m.DuplicateMesh()))
    del zoznam[:-4]   # pamätáme si najviac 4 verzie na kľúč
    if len(_REDUKCIE) > 8:
        _REDUKCIE.pop(next(iter(_REDUKCIE)))
    return m


def analyza_mesh(g, ina, delenie, diag):
    """Mesh objektu g + vzdialenosť každého vrcholu k objektu ina + plocha pri vrchole."""
    g = to_geom(g)
    if isinstance(g, rg.Brep):
        mp = rg.MeshingParameters.Default
        mp.MaximumEdgeLength = diag / float(delenie)
        mp.GridMinCount = 16
        m = rg.Mesh()
        for x in rg.Mesh.CreateFromBrep(g, mp) or []:
            m.Append(x)
    elif isinstance(g, rg.Mesh):
        # veľký mesh: na farebnú analýzu stačí zjednodušená kópia (hustotu riadi „Hustota“)
        ciel = int(delenie) * 200   # Hrubá 12k, Stredná 24k, Jemná 50k plôch
        if g.Faces.Count > ciel * 1.3:
            m = _zjednodus(g, ciel)
        else:
            m = g.DuplicateMesh()
    else:
        return None
    m.Faces.ConvertQuadsToTriangles()
    m.Normals.ComputeNormals()
    # ina = jeden objekt alebo zoznam (skupina) – berieme najbližší z nich
    ine = [to_geom(x) for x in (ina if isinstance(ina, (list, tuple)) else [ina])]
    vz = []
    for v in m.Vertices:
        p = rg.Point3d(v)
        vz.append(min(p.DistanceTo(closest(x, p)) for x in ine))
    # plocha pripadajúca na vrchol (kvôli percentám)
    w = [0.0] * m.Vertices.Count
    for f in m.Faces:
        pa, pb, pc = m.Vertices[f.A], m.Vertices[f.B], m.Vertices[f.C]
        A = rg.Vector3d.CrossProduct(rg.Vector3d(pb - pa), rg.Vector3d(pc - pa)).Length / 6.0
        w[f.A] += A; w[f.B] += A; w[f.C] += A
    return {"mesh": m, "d": vz, "w": w, "brep": g if isinstance(g, rg.Brep) else None,
            "g": g, "ine": ine,
            "pts": [rg.Point3d(v) for v in m.Vertices],
            "tri": [(f.A, f.B, f.C) for f in m.Faces]}


# ----- hraničné krivky (izočiary vzdialenosti na analyzačnom meshi)
def izociary(an, L):
    """Úseky, kde vzdialenosť = L. Každý bod: (Point3d, a, b, t) – leží na hrane a–b meshu."""
    P, ds = an["pts"], an["d"]
    segs = []
    for tri in an["tri"]:
        body = []
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            da, db = ds[a] - L, ds[b] - L
            if (da < 0) != (db < 0):
                t = da / (da - db)
                body.append((P[a] + (P[b] - P[a]) * t, a, b, t))
        if len(body) == 2:
            segs.append((body[0], body[1]))
    return segs


def _vzd_k_inym(an, p):
    return min(p.DistanceTo(closest(x, p)) for x in an["ine"])


def hranicne_krivky(an, L, tol):
    """Presné hraničné krivky na skutočnej geometrii (body dopresnené na hrane meshu)."""
    g = an["g"]
    P = an["pts"]
    cache = {}

    def presny(bod):
        _, a, b, t = bod
        key = (min(a, b), max(a, b))
        if key in cache:
            return cache[key]
        if a > b:
            a, b, t = b, a, 1.0 - t
        # regula falsi po hrane a–b, body premietnuté na skutočný povrch
        def f(s):
            q = closest(g, P[a] + (P[b] - P[a]) * s)
            return _vzd_k_inym(an, q) - L, q
        s0, s1 = 0.0, 1.0
        f0, q0 = f(s0); f1, q1 = f(s1)
        s, q = t, None
        for _ in range(6):
            if f1 == f0:
                break
            s = min(max(s0 - f0 * (s1 - s0) / (f1 - f0), 0.0), 1.0)
            fs, q = f(s)
            if abs(fs) <= tol * 0.1:
                break
            if (fs < 0) == (f0 < 0):
                s0, f0 = s, fs
            else:
                s1, f1 = s, fs
        if q is None:
            q = closest(g, P[a] + (P[b] - P[a]) * s)
        cache[key] = q
        return q

    ciary = []
    for b0, b1 in izociary(an, L):
        p0, p1 = presny(b0), presny(b1)
        if p0.DistanceTo(p1) > tol * 0.01:
            ciary.append(rg.LineCurve(p0, p1))
    if not ciary:
        return []
    out = []
    for c in rg.Curve.JoinCurves(ciary, tol * 2) or []:
        ok, pl = c.TryGetPolyline()
        if ok:
            pl.DeleteShortSegments(tol * 0.1)
            if pl.Count >= 2:
                out.append(rg.PolylineCurve(pl))
        else:
            out.append(c)
    return out


def _hue(t):
    """t 0..1 -> červená .. zelená .. modrá (ako Rhino analýzy)."""
    t = min(max(t, 0.0), 1.0)
    c = System.Drawing.Color.FromArgb
    stops = [(0.0, (230, 40, 40)), (0.25, (240, 200, 30)), (0.5, (40, 190, 70)),
             (0.75, (30, 200, 220)), (1.0, (40, 90, 230))]
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            k = (t - t0) / (t1 - t0)
            return c(*[int(c0[i] + (c1[i] - c0[i]) * k) for i in range(3)])
    return c(*stops[-1][1])


def zafarbi(an, lo, hi, plynule):
    """Nastaví farby vrcholov, vráti (plocha_blizko, plocha_norma, plocha_daleko)."""
    m, ds, ws = an["mesh"], an["d"], an["w"]
    farby = []
    sb = sn = sd = 0.0
    rozsah = max(hi - lo, 1e-9)
    for d, w in zip(ds, ws):
        if d < lo:
            farby.append(FARBA_BLIZKO); sb += w
        elif d > hi:
            farby.append(FARBA_DALEKO); sd += w
        else:
            farby.append(_hue((d - lo) / rozsah) if plynule else FARBA_NORMA); sn += w
    m.VertexColors.SetColors(System.Array[System.Drawing.Color](farby))
    return sb, sn, sd


# ----- skupiny objektov
def shortest_skupiny(GA, GB, tol=0.001):
    """Najkratšia medzi dvoma skupinami geometrií -> (d, pa, pb, i, j)."""
    best = None
    for i, a in enumerate(GA):
        for j, b in enumerate(GB):
            d, pa, pb = shortest(a, b, tol)
            if best is None or d < best[0]:
                best = (d, pa, pb, i, j)
    return best


def longest_skupiny(GA, GB):
    """Najdlhšia medzi dvoma skupinami geometrií -> (d, pa, pb, i, j)."""
    best = None
    for i, a in enumerate(GA):
        for j, b in enumerate(GB):
            d, pa, pb = longest(a, b)
            if best is None or d > best[0]:
                best = (d, pa, pb, i, j)
    return best


# ----- meranie v smere osi (len tam, kde sú objekty v zákryte)
NAZVY_OSI = "XYZ"


def _c(p, k):
    return p.X if k == 0 else (p.Y if k == 1 else p.Z)


def _priprav(G):
    out = []
    for g in G:
        g = to_geom(g)
        if isinstance(g, rg.Brep):
            out.append(("b", g, _as_mesh(g)))
        elif isinstance(g, rg.Mesh):
            out.append(("m", g, g))
        elif isinstance(g, rg.Curve):
            out.append(("c", g, None))
        elif isinstance(g, rg.Point3d):
            out.append(("p", g, None))
    return out


def _zasahy(P, line, presne, tol):
    """Body, kde lúč (rovnobežný s osou) prechádza plochami / meshami skupiny."""
    I = rg.Intersect.Intersection
    hits = []
    for typ, g, m in P:
        try:
            if typ == "b" and presne:
                ok, crvs, pts = I.CurveBrep(rg.LineCurve(line), g, tol)
                if ok:
                    hits.extend(pts)
                    for c in crvs:
                        hits += [c.PointAtStart, c.PointAtEnd]
            elif typ in ("b", "m") and m is not None:
                r = I.MeshLine(m, line)
                if isinstance(r, tuple):
                    r = r[0]
                hits.extend(r or [])
        except Exception:
            pass
    return hits


def osove_skupiny(GA, GB, k, tol=0.001):
    """Najkratšia a najdlhšia vzdialenosť v smere osi k (0=X, 1=Y, 2=Z), merané len
    tam, kde sú objekty v zákryte (prekrývajú sa pri pohľade v smere osi).
    -> ((d, pa, pb, 0, 0), (d, pa, pb, 0, 0)) alebo None, ak nie sú v zákryte."""
    i, j = [x for x in (0, 1, 2) if x != k]
    A, B = _priprav(GA), _priprav(GB)
    if not A or not B:
        return None

    def bb_of(P):
        bb = rg.BoundingBox.Empty
        for _, g, _m in P:
            bb.Union(bbox(g))
        return bb
    bA, bB = bb_of(A), bb_of(B)
    diag = max(bA.Diagonal.Length, bB.Diagonal.Length, 1e-6)
    lo = min(_c(bA.Min, k), _c(bB.Min, k)) - diag * 0.05 - 1.0
    hi = max(_c(bA.Max, k), _c(bB.Max, k)) + diag * 0.05 + 1.0

    def P3(u, v, w):
        c = [0.0, 0.0, 0.0]
        c[i], c[j], c[k] = u, v, w
        return rg.Point3d(c[0], c[1], c[2])

    def par(hA, hB):
        mn = mx = None
        for a in hA:
            for b in hB:
                d = abs(_c(a, k) - _c(b, k))
                if mn is None or d < mn[0]:
                    mn = (d, a, b)
                if mx is None or d > mx[0]:
                    mx = (d, a, b)
        return mn, mx

    def ev(u, v, presne, exA=(), exB=()):
        line = rg.Line(P3(u, v, lo), P3(u, v, hi))
        hA = _zasahy(A, line, presne, tol) + list(exA)
        hB = _zasahy(B, line, presne, tol) + list(exB)
        if not hA or not hB:
            return None
        return par(hA, hB)

    kand = []   # (výsledok ev, refine-funkcia(presne) -> param)

    # 1) mriežka lúčov v oblasti, kde sa prekrývajú obrysy (bounding boxy) skupín
    u0, u1 = max(_c(bA.Min, i), _c(bB.Min, i)), min(_c(bA.Max, i), _c(bB.Max, i))
    v0, v1 = max(_c(bA.Min, j), _c(bB.Min, j)), min(_c(bA.Max, j), _c(bB.Max, j))
    N = 40
    plochy = any(t in ("b", "m") for t, _, _ in A) and any(t in ("b", "m") for t, _, _ in B)
    if plochy and u1 >= u0 - tol and v1 >= v0 - tol:
        du, dv = max(u1 - u0, 0.0) / N, max(v1 - v0, 0.0) / N
        for a in range(N + 1):
            for b in range(N + 1):
                u, v = u0 + du * a, v0 + dv * b
                r = ev(u, v, False)
                if r is not None:
                    kand.append((r, ("g", u, v, max(du, dv, tol))))

    # 2) lúče cez body kriviek / bodov (krivka v zákryte s plochou druhej skupiny)
    for strana, P_vlastne in ((0, A), (1, B)):
        for typ, g, _m in P_vlastne:
            if typ == "c":
                ts = list(g.DivideByCount(300, True) or [])
                dt = g.Domain.Length / 300.0
                pts = [(t, g.PointAt(t)) for t in ts]
            elif typ == "p":
                g_ = g
                pts, dt = [(None, g_)], 0.0
            else:
                continue
            for t, q in pts:
                ex = ([q], ()) if strana == 0 else ((), [q])
                r = ev(_c(q, i), _c(q, j), False, *ex)
                if r is not None:
                    kand.append((r, ("c", strana, g, t, dt)))

    # 3) krivka × krivka / bod: priesečníky priemetov
    rov = rg.Plane(rg.Point3d.Origin, rg.Vector3d(*[1.0 if x == k else 0.0 for x in (0, 1, 2)]))
    xf = rg.Transform.PlanarProjection(rov)
    for ta, ga, _ in A:
        for tb, gb, _ in B:
            try:
                if ta == "c" and tb == "c":
                    pa_, pb_ = ga.DuplicateCurve(), gb.DuplicateCurve()
                    pa_.Transform(xf); pb_.Transform(xf)
                    for x in rg.Intersect.Intersection.CurveCurve(pa_, pb_, tol, tol) or []:
                        for tA, tB in ((x.ParameterA, x.ParameterB), (x.OverlapA.T1, x.OverlapB.T1)):
                            a, b = ga.PointAt(tA), gb.PointAt(tB)
                            r = par([a], [b])
                            kand.append((r, ("x",)))
                elif "p" in (ta, tb) and "b" not in (ta, tb) and "m" not in (ta, tb):
                    a = ga if ta == "p" else closest(ga, gb)
                    b = gb if tb == "p" else closest(gb, ga)
                    if ((_c(a, i) - _c(b, i)) ** 2 + (_c(a, j) - _c(b, j)) ** 2) ** 0.5 <= tol:
                        kand.append((par([a], [b]), ("x",)))
            except Exception:
                pass

    if not kand:
        return None

    # dopresnenie na skutočnej geometrii
    def f_z(param, presne=True):
        if param[0] == "g":
            return lambda x: ev(x[0], x[1], presne)
        if param[0] == "c":
            strana, g = param[1], param[2]

            def fc(x):
                t = min(max(x[0], g.Domain.Min), g.Domain.Max)
                q = g.PointAt(t)
                ex = ([q], ()) if strana == 0 else ((), [q])
                return ev(_c(q, i), _c(q, j), presne, *ex)
            return fc
        return None

    def start(param):
        if param[0] == "g":
            return (param[1], param[2]), [param[3], param[3]]
        if param[0] == "c" and param[3] is not None:
            return (param[3],), [param[4]]
        return None, None

    def hill(f, x, h, idx, lepsie):
        cur = f(x)
        if cur is None:
            return None
        min_h = [max(abs(hh) * 1e-4, 1e-9) for hh in h]
        for _ in range(400):
            if all(h[n] <= min_h[n] for n in range(len(h))):
                break
            zlepsil = False
            smery = [(-1,), (1,)] if len(x) == 1 else [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
            for s_ in smery:
                y = tuple(x[n] + s_[n] * h[n] for n in range(len(x)))
                r = f(y)
                if r is not None and lepsie(r[idx][0], cur[idx][0]):
                    x, cur, zlepsil = y, r, True
            if not zlepsil:
                h = [hh * 0.5 for hh in h]
        return cur

    def najlepsie(idx, lepsie):
        zor = sorted(kand, key=lambda c: c[0][idx][0], reverse=(idx == 1))
        best = None
        for r, param in zor[:4]:
            res = r[idx]
            f = f_z(param)
            x, h = start(param)
            if f is not None and x is not None:
                rr = hill(f, x, list(h), idx, lepsie)
                if rr is not None:
                    res = rr[idx]
            if best is None or lepsie(res[0], best[0]):
                best = res
        return best

    dmin = najlepsie(0, lambda a, b: a < b - 1e-12)
    dmax = najlepsie(1, lambda a, b: a > b + 1e-12)
    # pretínajúce sa objekty majú v zákryte vzdialenosť 0
    for _, ga, _m in A:
        for _, gb, _m2 in B:
            if dmin[0] > tol and _intersects(ga, gb, tol):
                d, pa, pb = shortest(ga, gb, tol)
                if d == 0:
                    dmin = (0.0, pa, pb)
    return (dmin[0], dmin[1], dmin[2], 0, 0), (dmax[0], dmax[1], dmax[2], 0, 0)


def osove_smer(GA, GB, vec, tol=0.001):
    """Ako osove_skupiny, ale v ľubovoľnom smere (vektor) – geometriu otočíme tak, aby smer bol Z."""
    vec = rg.Vector3d(vec)
    if not vec.Unitize():
        return None
    pl = rg.Plane(rg.Point3d.Origin, vec)
    xf = rg.Transform.PlaneToPlane(pl, rg.Plane.WorldXY)
    ok, spat = xf.TryGetInverse()

    def tr(g):
        g = to_geom(g)
        if isinstance(g, rg.Point3d):
            q = rg.Point3d(g); q.Transform(xf); return q
        d = g.Duplicate(); d.Transform(xf); return d

    res = osove_skupiny([tr(g) for g in GA], [tr(g) for g in GB], 2, tol)
    if res is None:
        return None
    out = []
    for d, pa, pb, i, j in res:
        pa, pb = rg.Point3d(pa), rg.Point3d(pb)
        pa.Transform(spat); pb.Transform(spat)
        out.append((d, pa, pb, i, j))
    return tuple(out)


# ----- krivka -> teleso: body na krivke a ich vzdialenosť k najbližšej ploche
C_BODY_KRIVKY = System.Drawing.Color.FromArgb(90, 200, 90)    # zelená – nastavovacie body


def len_krivky(G):
    return bool(G) and all(isinstance(to_geom(g), rg.Curve) for g in G)


def len_telesa(G):
    return bool(G) and all(isinstance(to_geom(g), (rg.Brep, rg.Mesh)) for g in G)


def krivka_k_telesu(K, T, n, tol=0.001):
    """K = krivky, T = telesá/plochy/meshe.
    -> {"min": (d, bod_krivky, bod_telesa), "max": (...), "body": [(...)...]}
    max = bod krivky najďalej od NAJBLIŽŠEJ plochy (nie odvrátená strana)."""
    K = [to_geom(g) for g in K]
    T = [to_geom(g) for g in T]

    def k_telesu(p):
        best = None
        for t_ in T:
            q = closest(t_, p)
            d = p.DistanceTo(q)
            if best is None or d < best[0]:
                best = (d, p, q)
        return best

    # najkratšia – presne (aj prienik krivky s telesom)
    mn = shortest_skupiny(K, T, tol)
    dmin = (mn[0], mn[1], mn[2])

    # najdlhšia – max cez krivku z (vzdialenosť k najbližšej ploche)
    dmax = None
    for c in K:
        dom = c.Domain
        ts = list(c.DivideByCount(300, True) or [dom.Min, dom.Max])
        best_t, best = None, None
        for t in ts:
            r = k_telesu(c.PointAt(t))
            if best is None or r[0] > best[0]:
                best_t, best = t, r
        h = dom.Length / 300.0
        t = best_t
        while h > dom.Length * 1e-7:
            zlepsil = False
            for t2 in (t - h, t + h):
                if dom.Min <= t2 <= dom.Max:
                    r = k_telesu(c.PointAt(t2))
                    if r[0] > best[0]:
                        t, best, zlepsil = t2, r, True
            if not zlepsil:
                h *= 0.5
        if dmax is None or best[0] > dmax[0]:
            dmax = best

    # nastavovacie body – n bodov rovnomerne po dĺžke každej krivky
    body = []
    for c in K:
        if c.IsClosed:
            ts = c.DivideByCount(n, True) or []
        else:
            ts = c.DivideByCount(max(n - 1, 1), True) or []
        for t in ts:
            body.append(k_telesu(c.PointAt(t)))
    return {"min": dmin, "max": dmax, "body": body}



def krivka_k_telesu_smer(K, T, vec, n, tol=0.001):
    """Body krivky premietnuté v smere vec na teleso (najbližší zásah na priamke cez bod).
    Body mimo zákrytu = None. -> {"min", "max", "body"} alebo None, ak nič nie je v zákryte."""
    K = [to_geom(g) for g in K]
    T = [to_geom(g) for g in T]
    u = rg.Vector3d(vec)
    if not u.Unitize():
        return None
    bb = rg.BoundingBox.Empty
    for g in K + T:
        bb.Union(bbox(g))
    L = bb.Diagonal.Length * 2.0 + 1.0
    I = rg.Intersect.Intersection

    def premietni(p):
        line = rg.Line(p - u * L, p + u * L)
        best = None
        for t_ in T:
            try:
                if isinstance(t_, rg.Brep):
                    ok, crvs, pts = I.CurveBrep(rg.LineCurve(line), t_, tol)
                    hits = list(pts) if ok else []
                    if ok:
                        for c in crvs:
                            hits += [c.PointAtStart, c.PointAtEnd]
                else:
                    r = I.MeshLine(t_, line)
                    hits = list((r[0] if isinstance(r, tuple) else r) or [])
            except Exception:
                hits = []
            for q in hits:
                d = abs((q - p) * u)
                if best is None or d < best[0]:
                    best = (d, p, q)
        return best

    def extrem(c, vacsi):
        dom = c.Domain
        ts = list(c.DivideByCount(300, True) or [dom.Min, dom.Max])
        best_t, best = None, None
        for t in ts:
            r = premietni(c.PointAt(t))
            if r is not None and (best is None or (r[0] > best[0] if vacsi else r[0] < best[0])):
                best_t, best = t, r
        if best is None:
            return None
        h, t = dom.Length / 300.0, best_t
        while h > dom.Length * 1e-7:
            zlepsil = False
            for t2 in (t - h, t + h):
                if dom.Min <= t2 <= dom.Max:
                    r = premietni(c.PointAt(t2))
                    if r is not None and (r[0] > best[0] if vacsi else r[0] < best[0]):
                        t, best, zlepsil = t2, r, True
            if not zlepsil:
                h *= 0.5
        return best

    dmin = dmax = None
    for c in K:
        a, b = extrem(c, False), extrem(c, True)
        if a is not None and (dmin is None or a[0] < dmin[0]):
            dmin = a
        if b is not None and (dmax is None or b[0] > dmax[0]):
            dmax = b
    if dmin is None:
        return None
    body = []
    for c in K:
        ts = (c.DivideByCount(n, True) if c.IsClosed else c.DivideByCount(max(n - 1, 1), True)) or []
        for t in ts:
            body.append(premietni(c.PointAt(t)))
    return {"min": dmin, "max": dmax, "body": body}


# ----- bod na objekte (kotva = poloha v parametroch objektu, aby bod išiel s objektom)
def kotva_bodu(oid, g, p, cast=0):
    return _kotva(oid, g, p) + (cast,)


def _kotva(oid, g, p):
    g = to_geom(g)
    if isinstance(g, rg.Point3d):
        return (oid, "p", None, p)
    if isinstance(g, rg.Curve):
        ok, t = g.ClosestPoint(p)
        return (oid, "c", t, p)
    if isinstance(g, rg.Brep):
        best = None
        for fi, f in enumerate(g.Faces):
            ok, u, v = f.ClosestPoint(p)
            if ok:
                d = f.PointAt(u, v).DistanceTo(p)
                if best is None or d < best[0]:
                    best = (d, fi, u, v)
        if best is not None:
            return (oid, "f", (best[1], best[2], best[3]), p)
    if isinstance(g, rg.Mesh):
        mp = g.ClosestMeshPoint(p, 0.0)
        if mp is not None:
            return (oid, "m", (mp.FaceIndex, tuple(mp.T)), p)
    return (oid, "x", None, p)


def bod_z_kotvy(doc, k):
    """Aktuálna poloha bodu na (možno posunutom) objekte; None, ak objekt zmizol."""
    oid, druh, data, p = k[:4]
    cast = k[4] if len(k) > 4 else 0
    o = doc.Objects.FindId(oid)
    if o is None:
        return None
    cc = casti(o)
    if not cc:
        return None
    g = to_geom(cc[min(cast, len(cc) - 1)])
    try:
        if druh == "p":
            return g
        if druh == "c":
            return g.PointAt(data)
        if druh == "f":
            fi, u, v = data
            return g.Faces[fi].PointAt(u, v)
        if druh == "m":
            fi, t = data
            return g.PointAt(fi, t[0], t[1], t[2], t[3])
    except Exception:
        pass
    return closest(g, p)   # zmenená topológia – aspoň najbližší bod



# ---------------------------------------------------------------- pravítko na kameru
def _farba_pozadia(vp):
    """Približná farba pozadia pohľadu (podľa režimu zobrazenia)."""
    zakl = Rhino.ApplicationSettings.AppearanceSettings.ViewportBackgroundColor
    try:
        da = vp.DisplayMode.DisplayAttributes
        m = str(da.FillMode)
        if "Solid" in m:
            return da.GetFill()[0]
        if "Gradient" in m:
            cc = [c for c in da.GetFill() if c is not None]
            if cc:
                return System.Drawing.Color.FromArgb(sum(c.R for c in cc) // len(cc),
                                                     sum(c.G for c in cc) // len(cc),
                                                     sum(c.B for c in cc) // len(cc))
    except Exception:
        pass
    return zakl


def _farby_pravitka(vp):
    """(farba pravítka, farba lemu): na tmavom pozadí svetlé, na svetlom tmavé."""
    c = _farba_pozadia(vp)
    jas = 0.299 * c.R + 0.587 * c.G + 0.114 * c.B
    if jas < 140:
        return (System.Drawing.Color.FromArgb(250, 250, 250),
                System.Drawing.Color.FromArgb(30, 30, 35))
    return (System.Drawing.Color.FromArgb(25, 25, 30),
            System.Drawing.Color.FromArgb(235, 235, 235))


def _projekcia_na_kameru(vp, A, B):
    """B premietnutý do roviny cez A kolmej na smer kamery (pri perspektíve po lúči z kamery).
    Na obrazovke leží B' presne tam, kde B – len v hĺbke bodu A."""
    n = rg.Vector3d(vp.CameraZ)
    pl = rg.Plane(A, n)
    if vp.IsParallelProjection:
        return pl.ClosestPoint(B)
    ln = rg.Line(vp.CameraLocation, B)
    ok, t = rg.Intersect.Intersection.LinePlane(ln, pl)
    return ln.PointAt(t) if ok else pl.ClosestPoint(B)


def _krok_pravitka(ppu):
    """Krok popisov (aspoň ~90 px od seba) a krok malých dielikov."""
    import math
    ciel = 110.0 / max(ppu, 1e-9)
    e = 10 ** math.floor(math.log10(ciel))
    for m in (1, 2, 5, 10):
        if m * e >= ciel:
            break
    krok = m * e
    return krok, krok / (5.0 if m == 5 else 2.0)


def _cislo(x):
    t = ("%.6f" % x).rstrip("0").rstrip(".")
    return "0" if t in ("-0", "") else t


def kresli_pravitko(disp, vp, A, B, doc, projekcia=True):
    """Nakreslí pravítko od A k B premietnutému na kameru. Vráti premietnutú dĺžku."""
    farba, lem = _farby_pravitka(vp)
    B2 = _projekcia_na_kameru(vp, A, B) if projekcia else B
    u = B2 - A
    L = u.Length
    if L < 1e-9:
        disp.DrawPoint(A, Rhino.Display.PointStyle.RoundSimple, 8, farba)
        return 0.0
    u.Unitize()
    # mierka (pixely na jednotku): pri projekcii je rovina v hĺbke A, v 3D berieme stred pravítka
    ok, ppu = vp.GetWorldToScreenScale(A if projekcia else (A + B2) / 2.0)
    if not ok or ppu <= 0:
        return L
    n = rg.Vector3d(vp.CameraZ)
    v = rg.Vector3d.CrossProduct(n, u)
    v.Unitize()
    dole = -rg.Vector3d(vp.CameraY) + 0.01 * rg.Vector3d(vp.CameraX)   # čísla pod čiarou (na obrazovke)
    if v * dole < 0:
        v = -v
    try:
        k = max(1.0, float(disp.DpiScale))     # Retina: hrúbky a písmo väčšie
    except Exception:
        k = 1.0
    krok, maly = _krok_pravitka(ppu)
    pocet = int(L / maly + 1e-6)
    ciary = [(A, B2, 2)]
    popisy = []
    for i in range(pocet + 1):
        x = i * maly
        p = A + u * x
        velky = abs(x / krok - round(x / krok)) < 1e-6
        ciary.append((p, p - v * ((14.0 if velky else 8.0) / ppu), 2 if velky else 1))
        if velky:
            popisy.append((p + v * (16.0 / ppu), _cislo(x)))
    ciary.append((B2, B2 - v * (14.0 / ppu), 2))           # koncový dielik
    # pravítko vždy navrchu (bez hĺbkového testu)
    try:
        disp.EnableDepthTesting(False)
        disp.EnableDepthWriting(False)
    except Exception:
        pass
    for a, b, h in ciary:
        disp.DrawLine(a, b, farba, max(1, int(round(h * k))))
    vyska = int(round(13 * k))
    pismo = "Arial Bold"
    for p, t in popisy:
        sp = vp.WorldToClient(p)
        o = 1.0 * k
        for dx, dy in ((-o, 0), (o, 0), (0, -o), (0, o)):    # lem len okolo čísel
            disp.Draw2dText(t, lem, rg.Point2d(sp.X + dx, sp.Y + dy), True, vyska, pismo)
        disp.Draw2dText(t, farba, sp, True, vyska, pismo)
    disp.DrawPoint(A, Rhino.Display.PointStyle.RoundSimple, 5, farba)
    disp.DrawPoint(B2, Rhino.Display.PointStyle.RoundSimple, 5, farba)
    disp.DrawDot((A + B2) / 2.0 - v * (36.0 / ppu), fmt(L, doc), farba, System.Drawing.Color.FromArgb(
        255 - farba.R, 255 - farba.G, 255 - farba.B))
    try:
        disp.EnableDepthTesting(True)
        disp.EnableDepthWriting(True)
    except Exception:
        pass
    return L


def _so_skrytym_oknom(fn):
    """Počas merania pravítkom okno pluginu skryjeme, potom ho vrátime."""
    okno = sc.sticky.get(STICKY)
    skryte = False
    try:
        if okno is not None and okno.Visible:
            okno.Visible = False
            skryte = True
    except Exception:
        pass
    try:
        fn()
    finally:
        if skryte:
            try:
                okno.Visible = True
                okno.BringToFront()
            except Exception:
                pass


def pravitko():
    """Pravítko na kameru: 2 body (s uchopovými režimami), meria vzdialenosť tak, ako ju vidíš
    v pohľade – nie v 3D. Odmerané pravítko ostane „prilepené na monitore“ až do konca príkazu."""
    _so_skrytym_oknom(_pravitko_meraj)


def pravitko3d():
    """Pravítko 3D: bod na hociktorom objekte -> bod na inom objekte, skutočná 3D vzdialenosť.
    Pravítka ostanú v scéne až do konca príkazu, voľba Vložiť ich zapečie do scény."""
    _so_skrytym_oknom(_pravitko3d_meraj)


# ----- pravítko prilepené na monitore (2D, v súradniciach obrazovky)
def _zmraz_pravitko(vp, A, B, doc):
    """Odfotí pravítko v pohľade: body na obrazovke, dĺžka a mierka v čase merania."""
    B2 = _projekcia_na_kameru(vp, A, B)
    ok, ppu = vp.GetWorldToScreenScale(A)
    farba, lem = _farby_pravitka(vp)
    sa, sb = vp.WorldToClient(A), vp.WorldToClient(B2)
    return {"vid": vp.Id, "a": (sa.X, sa.Y), "b": (sb.X, sb.Y), "L": (B2 - A).Length,
            "ppu": ppu if ok and ppu > 0 else 1.0, "farba": farba, "lem": lem}


def _kresli_zmrazene(disp, vp, z, doc):
    if vp.Id != z["vid"]:
        return
    try:
        k = max(1.0, float(disp.DpiScale))
    except Exception:
        k = 1.0
    PF = System.Drawing.PointF
    ax, ay = z["a"]
    bx, by = z["b"]
    d = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
    farba, lem, L, ppu = z["farba"], z["lem"], z["L"], z["ppu"]
    if d < 1:
        return
    ux, uy = (bx - ax) / d, (by - ay) / d
    vx, vy = -uy, ux                       # kolmica – na obrazovke smerom nadol (y rastie nadol)
    if vy < 0 or (abs(vy) < 1e-9 and vx < 0):
        vx, vy = -vx, -vy
    krok, maly = _krok_pravitka(ppu)
    pocet = int(L / maly + 1e-6)

    def bod(x, kolmo):
        px = x * ppu
        return PF(float(ax + ux * px + vx * kolmo), float(ay + uy * px + vy * kolmo))

    disp.Draw2dLine(PF(float(ax), float(ay)), PF(float(bx), float(by)), farba, float(2 * k))
    vyska = int(round(13 * k))
    for i in range(pocet + 1):
        x = i * maly
        velky = abs(x / krok - round(x / krok)) < 1e-6
        disp.Draw2dLine(bod(x, 0), bod(x, -(14.0 if velky else 8.0)), farba, float((2 if velky else 1) * k))
        if velky:
            p = bod(x, 16.0)
            t = _cislo(x)
            o = 1.0 * k
            for dx, dy in ((-o, 0), (o, 0), (0, -o), (0, o)):
                disp.Draw2dText(t, lem, rg.Point2d(p.X + dx, p.Y + dy), True, vyska, "Arial Bold")
            disp.Draw2dText(t, farba, rg.Point2d(p.X, p.Y), True, vyska, "Arial Bold")
    disp.Draw2dLine(PF(float(bx), float(by)), PF(float(bx - vx * 14), float(by - vy * 14)), farba, float(2 * k))
    stred = ((ax + bx) / 2.0 - vx * 34, (ay + by) / 2.0 - vy * 34)
    disp.DrawDot(float(stred[0]), float(stred[1]), fmt(L, doc), farba,
                 System.Drawing.Color.FromArgb(255 - farba.R, 255 - farba.G, 255 - farba.B))


def _pravitko_meraj():
    doc = Rhino.RhinoDoc.ActiveDoc
    hotove = []            # zmrazené pravítka (ostanú na obrazovke do konca príkazu)

    def kresli_hotove(sender, e):
        for z in hotove:
            try:
                _kresli_zmrazene(e.Display, e.Viewport, z, doc)
            except Exception:
                pass

    # Počas GetPoint Rhino čiary z DrawForeground nekreslí (ostali len texty) –
    # pravítka kreslíme aj cez DynamicDraw každého výberu bodu.
    Rhino.Display.DisplayPipeline.DrawForeground += kresli_hotove
    try:
        while True:
            gp = Rhino.Input.Custom.GetPoint()
            gp.SetCommandPrompt("Camera ruler – first point (Enter = done)" if hotove
                                else "Camera ruler – first point")
            gp.AcceptNothing(True)
            gp.DynamicDraw += kresli_hotove
            if gp.Get() != Rhino.Input.GetResult.Point:
                break
            A = gp.Point()

            gp2 = Rhino.Input.Custom.GetPoint()
            gp2.SetCommandPrompt("Camera ruler – second point")

            def dyn(sender, e, A=A):
                kresli_hotove(sender, e)
                try:
                    kresli_pravitko(e.Display, e.Viewport, A, e.CurrentPoint, doc)
                except Exception:
                    pass

            gp2.DynamicDraw += dyn
            if gp2.Get() != Rhino.Input.GetResult.Point:
                break
            B = gp2.Point()
            vp = gp2.View().ActiveViewport
            z = _zmraz_pravitko(vp, A, B, doc)
            hotove.append(z)
            print("Camera ruler: %s  (in 3D: %s)" % (fmt(z["L"], doc), fmt(A.DistanceTo(B), doc)))
            doc.Views.Redraw()
    finally:
        Rhino.Display.DisplayPipeline.DrawForeground -= kresli_hotove
        doc.Views.Redraw()


# ----- pravítko 3D (body na objektoch v scéne)
def _scena_na_vyber(doc):
    """Viditeľné plochy, telesá, meshe a bloky scény -> [(brep alebo mesh, bbox)]."""
    st = Rhino.DocObjects.ObjectEnumeratorSettings()
    st.VisibleFilter = True
    st.HiddenObjects = False
    st.LockedObjects = True
    T = Rhino.DocObjects.ObjectType
    st.ObjectTypeFilter = T.Brep | T.Surface | T.Extrusion | T.Mesh | T.SubD | T.InstanceReference
    out = []
    for o in doc.Objects.GetObjectList(st):
        try:
            for g in casti(o):
                g = to_geom(g)
                if isinstance(g, (rg.Brep, rg.Mesh)):
                    out.append((g, g.GetBoundingBox(False)))
        except Exception:
            pass
    return out


def _zasah_v_scene(scena, vp, wx, wy, tol):
    """Prvá plocha pod kurzorom (najbližšie ku kamere) alebo None."""
    ok, line = vp.GetFrustumLine(float(wx), float(wy))
    if not ok:
        return None
    cam = vp.CameraLocation
    if line.From.DistanceTo(cam) > line.To.DistanceTo(cam):   # GetFrustumLine ide od zadnej roviny
        line = rg.Line(line.To, line.From)
    I = rg.Intersect.Intersection
    kand = []
    for g, bb in scena:
        ok2, iv = I.LineBox(line, bb, tol)
        if ok2:
            kand.append((max(iv.Min, 0.0), g))
    kand.sort(key=lambda c: c[0])
    lc = None
    best = None
    for tmin, g in kand:
        if best is not None and line.PointAt(tmin).DistanceTo(line.From) > best[0]:
            break
        pts = []
        try:
            if isinstance(g, rg.Brep):
                if lc is None:
                    lc = rg.LineCurve(line)
                ok3, _c, ps = I.CurveBrep(lc, g, tol)
                if ok3:
                    pts = list(ps)
            else:
                r = I.MeshLine(g, line)
                if isinstance(r, tuple):
                    r = r[0]
                pts = list(r or [])
        except Exception:
            pts = []
        for q in pts:
            d = line.From.DistanceTo(q)
            if best is None or d < best[0]:
                best = (d, q)
    return best[1] if best else None


def kresli_pravitko3d(disp, vp, A, B, doc):
    """Pravítko medzi dvoma bodmi v 3D (bez projekcie). Vráti dĺžku."""
    return kresli_pravitko(disp, vp, A, B, doc, projekcia=False)


def _vloz_pravitka(doc, merania):
    """Zapečie pravítka do scény: čiara + bodka s hodnotou, zoskupené, vo vrstve LAYER."""
    li = doc.Layers.FindByFullPath(LAYER, -1)
    if li < 0:
        li = doc.Layers.Add(LAYER, C_MIN)
    zn = doc.BeginUndoRecord("3D ruler – bake")
    try:
        for A, B in merania:
            t = fmt(A.DistanceTo(B), doc)
            at = Rhino.DocObjects.ObjectAttributes()
            at.LayerIndex = li
            at.Name = "ruler %s" % t
            ids = [doc.Objects.AddLine(A, B, at), doc.Objects.AddTextDot(t, (A + B) / 2.0, at)]
            gi = doc.Groups.Add()
            for i in ids:
                doc.Groups.AddToGroup(gi, i)
    finally:
        doc.EndUndoRecord(zn)
    doc.Views.Redraw()


def _pravitko3d_meraj():
    doc = Rhino.RhinoDoc.ActiveDoc
    tol = doc.ModelAbsoluteTolerance
    scena = _scena_na_vyber(doc)
    merania = []           # (A, B) – nevložené pravítka
    kurzor = [None]        # posledná poloha myši (pohľad, x, y)

    def kresli_merania(sender, e):
        for A, B in merania:
            try:
                kresli_pravitko3d(e.Display, e.Viewport, A, B, doc)
            except Exception:
                pass

    def pohyb(sender, e):
        try:
            kurzor[0] = (e.Viewport, e.WindowPoint.X, e.WindowPoint.Y)
        except Exception:
            kurzor[0] = None

    def bod_na_objekte(gp, aktualny):
        """Uchopový režim má prednosť; inak plocha pod kurzorom; inak bod v rovine (CPlane)."""
        try:
            if int(gp.OsnapEventType) != 0:     # uchopový režim (koniec, stred…) niečo chytil
                return aktualny
        except Exception:
            pass
        if kurzor[0] is not None:
            vp, x, y = kurzor[0]
            q = _zasah_v_scene(scena, vp, x, y, tol)
            if q is not None:
                return q
        return aktualny

    Rhino.Display.DisplayPipeline.DrawForeground += kresli_merania
    try:
        while True:
            gp = Rhino.Input.Custom.GetPoint()
            gp.SetCommandPrompt("3D ruler – first point (Enter = done)")
            gp.AcceptNothing(True)
            o_vloz = gp.AddOption("Bake") if merania else -1
            gp.MouseMove += pohyb

            def dyn1(sender, e):
                kresli_merania(sender, e)
                try:
                    q = bod_na_objekte(sender, e.CurrentPoint)
                    farba, _ = _farby_pravitka(e.Viewport)
                    e.Display.DrawPoint(q, Rhino.Display.PointStyle.RoundSimple, 5, farba)
                except Exception:
                    pass

            gp.DynamicDraw += dyn1
            r = gp.Get()
            if r == Rhino.Input.GetResult.Option and gp.OptionIndex() == o_vloz:
                _vloz_pravitka(doc, merania)
                print("3D ruler: baked to layer “%s”: %d" % (LAYER, len(merania)))
                merania = []
                continue
            if r != Rhino.Input.GetResult.Point:
                break
            A = bod_na_objekte(gp, gp.Point())

            gp2 = Rhino.Input.Custom.GetPoint()
            gp2.SetCommandPrompt("3D ruler – second point")
            gp2.MouseMove += pohyb

            def dyn2(sender, e, A=A):
                kresli_merania(sender, e)
                try:
                    kresli_pravitko3d(e.Display, e.Viewport, A, bod_na_objekte(sender, e.CurrentPoint), doc)
                except Exception:
                    pass

            gp2.DynamicDraw += dyn2
            if gp2.Get() != Rhino.Input.GetResult.Point:
                break
            B = bod_na_objekte(gp2, gp2.Point())
            merania.append((A, B))
            print("3D ruler: %s" % fmt(A.DistanceTo(B), doc))
            doc.Views.Redraw()
    finally:
        Rhino.Display.DisplayPipeline.DrawForeground -= kresli_merania
        doc.Views.Redraw()


# ---------------------------------------------------------------- okno
class Stav(object):
    def __init__(self):
        self.ids = [[], []]   # skupina 1, skupina 2 (zoznamy Guid)
        self.body = [None, None]
        self.body_krivky = []   # [(d, bod na krivke, bod na telese)] – režim krivka -> teleso
        self.krivka = None   # Guid krivky, ktorej smer sa používa pri meraní „v smere krivky“   # vybraný bod na skupine 1 / 2 (kotva) alebo None = celá skupina
        self.dmin = None   # (d, pa, pb)
        self.dmax = None
        self.an = []         # analýzy oboch objektov
        self.svieti = False
        self.ukaz_hrany = True


def fmt(d, doc):
    try:
        unit = doc.GetUnitSystemName(True, False, False, True)
    except Exception:
        unit = ""
    return "%.3f %s" % (d, unit)


def popis_skupiny(doc, ids):
    if not ids:
        return "– not set –"
    if len(ids) == 1:
        return popis(doc, ids[0])
    zive = [doc.Objects.FindId(i) for i in ids]
    zive = [o for o in zive if o is not None]
    druhy = {}
    for o in zive:
        k = popis(doc, o.Id).split("  (")[0].split(" “")[0]
        druhy[k] = druhy.get(k, 0) + 1
    n = len(zive)
    slovo = "objects" if 2 <= n <= 4 else "objects"
    return "%d %s: %s" % (n, slovo, ", ".join("%d× %s" % (v, k) for k, v in druhy.items()))


def popis(doc, oid):
    if oid is None:
        return "– not set –"
    o = doc.Objects.FindId(oid)
    if o is None:
        return "– deleted –"
    g = o.Geometry
    if je_blok(o):
        try:
            meno_bloku = o.InstanceDefinition.Name
        except Exception:
            meno_bloku = ""
        return "block%s  (layer %s)" % ((" “%s”" % meno_bloku) if meno_bloku else "",
                                       Rhino.RhinoDoc.ActiveDoc.Layers[o.Attributes.LayerIndex].Name)
    nazov = {"Brep": "solid/surface", "Extrusion": "extrusion", "Mesh": "mesh",
             "NurbsCurve": "curve", "PolyCurve": "curve", "PolylineCurve": "polyline",
             "LineCurve": "line", "ArcCurve": "arc", "Point": "point", "SubD": "SubD",
             "NurbsSurface": "surface", "PlaneSurface": "surface"}.get(type(g).__name__, type(g).__name__)
    meno = o.Attributes.Name
    return "%s%s  (layer %s)" % (nazov, (" “%s”" % meno) if meno else "",
                                  doc.Layers[o.Attributes.LayerIndex].Name)


def otvor_okno():
    stare = sc.sticky.get(STICKY)
    if stare is not None:
        try:
            stare.BringToFront()
            return stare
        except Exception:
            pass

    stav = Stav()
    f = forms.Form()
    f.Title = "Distance Measure " + VERZIA
    f.Padding = drawing.Padding(12)
    f.Resizable = True
    f.Topmost = True
    # Na Macu bez Owner – s ním sa okno na Retine pri ťahaní trhá.
    # Namiesto toho sa okno skryje, keď sa prepneš do inej aplikácie (nastavené po Show).
    if not Rhino.Runtime.HostUtils.RunningOnOSX:
        try:
            f.Owner = Rhino.UI.RhinoEtoApp.MainWindow
        except Exception:
            pass

    def lab(text="", bold=False, color=None, align=None):
        l = forms.Label()
        l.Text = text
        l.VerticalAlignment = forms.VerticalAlignment.Center
        if bold:
            l.Font = drawing.Font(l.Font.Family, l.Font.Size, drawing.FontStyle.Bold)
        if color is not None:
            l.TextColor = color
        if align is not None:
            l.TextAlignment = align
        return l

    def btn(text, handler):
        b = forms.Button()
        b.Text = text
        b.Click += handler
        return b

    def row(*ctrls, **kw):
        cells = [forms.TableCell(c, i == len(ctrls) - 1 and kw.get("scale", True)) for i, c in enumerate(ctrls)]
        return forms.TableRow(*cells)

    lbl = [lab(), lab()]
    status = lab("Select objects in Rhino and press “Set” next to Group 1.")
    status.Wrap = forms.WrapMode.Word
    status.Height = 36          # pevné miesto na 2 riadky – dlhší text neposúva tlačidlá
    status.VerticalAlignment = forms.VerticalAlignment.Top
    SPOSOBY = ["Nearest / farthest points (3D)",
               "Along X axis (overlapping objects)", "Along Y axis (overlapping objects)", "Along Z axis (overlapping objects)",
               "Along camera view (overlapping)", "Along a curve (overlapping)"]
    S_KAMERA, S_KRIVKA = 4, 5
    dd_sposob = forms.DropDown()
    for t in SPOSOBY:
        dd_sposob.Items.Add(t)
    dd_sposob.SelectedIndex = 0

    def smer_kamery():
        doc = Rhino.RhinoDoc.ActiveDoc
        v = doc.Views.ActiveView
        if v is None:
            return None, ""
        vp = v.ActiveViewport
        return rg.Vector3d(vp.CameraDirection), vp.Name

    def smer_krivky():
        """Smer krivky od začiatku po koniec -> (vektor, krivka) alebo (None, dôvod)."""
        if stav.krivka is None:
            return None, "Pick a direction curve: select a curve in Rhino and press “Direction curve = selected”."
        o = Rhino.RhinoDoc.ActiveDoc.Objects.FindId(stav.krivka)
        if o is None or not isinstance(o.Geometry, rg.Curve):
            return None, "The direction curve was deleted – pick a new one."
        c = o.Geometry
        v = c.PointAtEnd - c.PointAtStart
        if v.Length <= Rhino.RhinoDoc.ActiveDoc.ModelAbsoluteTolerance:
            return None, "The direction curve is closed – its start and end must differ."
        return v, c

    def smer_merania():
        """None = klasické 3D; inak {"vec", "k" (index osi alebo None), "v" (text)} alebo {"chyba"}."""
        i = dd_sposob.SelectedIndex
        if 1 <= i <= 3:
            k = i - 1
            v = [0.0, 0.0, 0.0]; v[k] = 1.0
            return {"vec": rg.Vector3d(*v), "k": k, "v": "along the %s axis" % NAZVY_OSI[k]}
        if i == S_KAMERA:
            v, meno = smer_kamery()
            if v is None:
                return {"chyba": "No active viewport."}
            return {"vec": v, "k": None, "v": "along the %s view" % meno}
        if i == S_KRIVKA:
            v, c = smer_krivky()
            if v is None:
                return {"chyba": c}
            return {"vec": v, "k": None, "v": "along the curve"}
        return None

    lab_min, lab_max = forms.CheckBox(), forms.CheckBox()
    lab_min.Text, lab_max.Text = "Shortest distance", "Longest distance"
    lab_min.Checked = lab_max.Checked = True
    lab_min.ToolTip = lab_max.ToolTip = "Show (and bake) this distance in the scene"
    lab_min.CheckedChanged += lambda s, e: Rhino.RhinoDoc.ActiveDoc.Views.Redraw()
    ch_kb = forms.CheckBox()
    ch_kb.Text = "Curve → solid: points on curve"
    ch_kb.ToolTip = ("One group = curves only, the other = solids / surfaces / meshes.\n"
                     "The given number of points is placed on the curve and each is measured to the nearest surface.\n"
                     "Longest = the curve point farthest from its nearest surface.")
    n_kb = forms.NumericStepper()
    n_kb.MinValue, n_kb.MaxValue, n_kb.DecimalPlaces, n_kb.Increment = 2, 500, 0, 1
    n_kb.Value = 5
    n_kb.Width = 70
    lbl_kb = lab("")
    lbl_kb.Wrap = forms.WrapMode.Word
    lbl_kb.TextColor = drawing.Color.FromArgb(C_BODY_KRIVKY.R, C_BODY_KRIVKY.G, C_BODY_KRIVKY.B)
    lab_max.CheckedChanged += lambda s, e: Rhino.RhinoDoc.ActiveDoc.Views.Redraw()

    def zmena_sposobu(sender, e):
        i = dd_sposob.SelectedIndex
        o = {1: " along X", 2: " along Y", 3: " along Z", S_KAMERA: " in view", S_KRIVKA: " along curve"}.get(i, "")
        lab_min.Text = "Shortest distance" + o
        lab_max.Text = "Longest distance" + o
        b_krivka.Enabled = i == S_KRIVKA
        posl_kamera[0] = None
        if kompletne():
            zmeraj(nove_hranice=False)
        elif i == S_KRIVKA and stav.krivka is None:
            status.Text = "Select a curve in Rhino and press “Direction curve = selected”."
        Rhino.RhinoDoc.ActiveDoc.Views.Redraw()

    # ---- krivka smeru (živá – po jej zmene sa meranie prepočíta)
    lbl_krivka = lab("– not set –", color=drawing.Color.FromArgb(120, 120, 120))

    def vyber_krivku(sender, e):
        doc = Rhino.RhinoDoc.ActiveDoc
        krivky = [o for o in doc.Objects.GetSelectedObjects(False, False) if isinstance(o.Geometry, rg.Curve)]
        if not krivky:
            varuj("First select one curve in Rhino (direction from its start to its end), then press the button.")
            return
        o = krivky[0]
        if str(o.Id) in [str(x) for x in vsetky_ids()]:
            varuj("This curve is in a measured group – use another curve for the direction.")
            return
        stav.krivka = o.Id
        doc.Objects.UnselectAll()
        obnov_krivku()
        if kompletne():
            zmeraj(nove_hranice=False)
        else:
            status.Text = "Direction curve set."
        doc.Views.Redraw()

    def obnov_krivku():
        doc = Rhino.RhinoDoc.ActiveDoc
        if stav.krivka is None:
            lbl_krivka.Text = "– not set –"
        elif doc.Objects.FindId(stav.krivka) is None:
            lbl_krivka.Text = "– deleted –"
        else:
            lbl_krivka.Text = popis(doc, stav.krivka).split("  (")[0] + "  (direction: start → end)"

    b_krivka = btn("Direction curve = selected", vyber_krivku)
    b_krivka.Width = 170
    b_krivka.Enabled = False

    # ---- smer kamery – sledujeme otáčanie pohľadu
    posl_kamera = [None]       # posledný smer, s ktorým sme merali
    kamera_zmena = [None, 0.0]  # nový smer a čas, kedy sa naposledy menil

    def kontrola_kamery():
        if dd_sposob.SelectedIndex != S_KAMERA or not kompletne():
            return
        v, _ = smer_kamery()
        if v is None:
            return
        v.Unitize()
        if posl_kamera[0] is None:
            posl_kamera[0] = v
            return
        if v.IsParallelTo(posl_kamera[0], 1e-4) == 1:
            kamera_zmena[0] = None
            return
        teraz = System.Environment.TickCount / 1000.0
        if kamera_zmena[0] is None or not v.IsParallelTo(kamera_zmena[0], 1e-4) == 1:
            kamera_zmena[0], kamera_zmena[1] = v, teraz   # ešte sa hýbe
            return
        if teraz - kamera_zmena[1] >= 0.3:              # pohľad sa ustálil -> prepočet
            posl_kamera[0] = v
            kamera_zmena[0] = None
            zmeraj(nove_hranice=False)

    # ---- zvýraznené upozornenie
    FARBA_VAROVANIE = drawing.Color.FromArgb(255, 226, 190)
    FARBA_VAR_TEXT = drawing.Color.FromArgb(150, 50, 0)
    status_obal = forms.Panel()
    status_obal.Padding = drawing.Padding(8, 6)
    status_obal.Content = status
    var_flag = [False]
    var_farby = [False]   # sú práve nastavené farby upozornenia?
    zakl_farba = status.TextColor

    def varuj(text):
        var_flag[0] = True
        status.Text = "⚠  " + text
        status_obal.BackgroundColor = FARBA_VAROVANIE
        status.TextColor = FARBA_VAR_TEXT
        var_farby[0] = True
        var_flag[0] = False

    def normalny_status(sender=None, e=None):
        # rámček len pri upozornení (text začína ⚠); inak bežný vzhľad.
        # Farby meníme len keď treba – každé nastavenie prekreslí okno (trhaný pohyb okna).
        if var_farby[0] and not var_flag[0] and not (status.Text or "").startswith("⚠"):
            status_obal.BackgroundColor = drawing.Colors.Transparent
            status.TextColor = zakl_farba
            var_farby[0] = False

    status.TextChanged += normalny_status
    lbl_bod = [lab(color=drawing.Color.FromArgb(120, 120, 120)), lab(color=drawing.Color.FromArgb(120, 120, 120))]
    bx = []
    for i in (0, 1):
        x = forms.Button()
        x.Text = "✕"
        x.Width = 34
        x.ToolTip = "Clear point – measure the whole group"
        bx.append(x)
    v_min = lab("–", bold=True, color=drawing.Color.FromArgb(230, 40, 120), align=forms.TextAlignment.Right)
    v_max = lab("–", bold=True, color=drawing.Color.FromArgb(40, 120, 230), align=forms.TextAlignment.Right)

    def vsetky_ids():
        return stav.ids[0] + stav.ids[1]

    def kompletne():
        return bool(stav.ids[0]) and bool(stav.ids[1])

    def objekty(idx):
        doc = Rhino.RhinoDoc.ActiveDoc
        return [doc.Objects.FindId(i) for i in stav.ids[idx]]

    # ---- zvýraznenie meraných objektov ako výber v Rhine
    ch_zvyrazni = forms.CheckBox()
    ch_zvyrazni.Text = "Highlight measured objects in group colour (1 orange, 2 teal)"
    ch_zvyrazni.Checked = False

    # Rhino „highlight“ = presne ten istý vzhľad ako označený objekt (farba výberu z nastavení),
    # ale objekt nemusí byť označený.
    zvyraznene = set()   # str(id) objektov, ktoré sme zvýraznili my

    def zvyrazni(prekresli=True):
        """Zvýraznenie kreslíme sami farbou skupiny – nesmie vyzerať ako výber v Rhine."""
        zrus_zvyraznenie()     # zruš prípadný starý natívny highlight
        doc = Rhino.RhinoDoc.ActiveDoc
        for oid in vsetky_ids():
            o = doc.Objects.FindId(oid)
            if o is not None and o.IsHighlighted(False) and not o.IsSelected(False):
                o.Highlight(False)
        for i in (0, 1):
            lbl[i].TextColor = (drawing.Color.FromArgb(C_SK[i].R, C_SK[i].G, C_SK[i].B)
                                if ch_zvyrazni.Checked and stav.ids[i] else zakl_lbl_farba)
        if prekresli:
            Rhino.RhinoDoc.ActiveDoc.Views.Redraw()

    zakl_lbl_farba = lbl[0].TextColor
    hrany_cache = {}   # (id, runtime serial) -> zoznam kriviek na kreslenie

    def hrany_objektu(o):
        k = (str(o.Id), o.RuntimeSerialNumber)
        if k in hrany_cache:
            return hrany_cache[k]
        if je_blok(o):
            out = []
            for g in casti(o):
                try:
                    if isinstance(g, rg.Curve):
                        out.append(("krivky", [g]))
                    elif isinstance(g, rg.Point):
                        out.append(("bod", g.Location))
                    elif isinstance(g, rg.Mesh):
                        out.append(("mesh", g))
                    elif isinstance(g, rg.Brep):
                        out.append(("brep", ([e.DuplicateCurve() for e in g.Edges], g)))
                except Exception:
                    pass
            out = ("viac", out)
            hrany_cache[k] = out
            return out
        g = o.Geometry
        out = ("nic", None)
        try:
            if isinstance(g, rg.Curve):
                out = ("krivky", [g])
            elif isinstance(g, rg.Point):
                out = ("bod", g.Location)
            elif isinstance(g, rg.Mesh):
                out = ("mesh", g)
            else:
                b = to_geom(g)
                if isinstance(b, rg.Brep):
                    out = ("brep", ([e.DuplicateCurve() for e in b.Edges], b))
        except Exception:
            pass
        if len(hrany_cache) > 200:
            hrany_cache.clear()
        hrany_cache[k] = out
        return out

    obrys_cache = {}   # (id, serial, kamera) -> obrysové krivky

    def obrys(o, b, vp):
        """Silueta telesa z pohľadu kamery (aby bolo vidno aj guľu a hladké plochy)."""
        par = vp.IsParallelProjection
        cam = vp.CameraDirection if par else rg.Vector3d(vp.CameraLocation)
        k = (str(o.Id), o.RuntimeSerialNumber, str(vp.Id), par,
             round(cam.X, 3), round(cam.Y, 3), round(cam.Z, 3))
        if k in obrys_cache:
            return obrys_cache[k]
        tol = Rhino.RhinoDoc.ActiveDoc.ModelAbsoluteTolerance
        out = []
        try:
            typ = rg.SilhouetteType.Projecting
            if par:
                sil = rg.Silhouette.Compute(b, typ, rg.Vector3d(vp.CameraDirection), tol * 10, 0.02)
            else:
                sil = rg.Silhouette.Compute(b, typ, vp.CameraLocation, tol * 10, 0.02)
            out = [x.Curve for x in (sil or []) if x.Curve is not None]
        except Exception:
            out = []
        if len(obrys_cache) > 100:
            obrys_cache.clear()
        obrys_cache[k] = out
        return out

    def kresli_zvyraznenie(sender, e):
        if not ch_zvyrazni.Checked:
            return
        doc = Rhino.RhinoDoc.ActiveDoc
        for i in (0, 1):
            col = C_SK[i]
            for oid in stav.ids[i]:
                o = doc.Objects.FindId(oid)
                if o is None or not o.Visible or o.IsSelected(False):
                    continue    # označený objekt kreslí Rhino farbou výberu
                druh, data = hrany_objektu(o)
                # posun nepatrne ku kamere, aby farebné hrany prekryli čierne hrany Rhina
                vp = e.Viewport
                obb = bbox_objektu(o)
                c = obb.Center
                if vp.IsParallelProjection:
                    smer = -rg.Vector3d(vp.CameraDirection)
                    dlzka = obb.Diagonal.Length * 0.004
                else:
                    smer = vp.CameraLocation - c
                    dlzka = smer.Length * 0.003
                smer.Unitize()
                e.Display.PushModelTransform(rg.Transform.Translation(smer * dlzka))
                try:
                    kresli_druh(e, o, druh, data, col)
                finally:
                    e.Display.PopModelTransform()

    def kresli_druh(e, o, druh, data, col):
        if druh == "viac":
            for d2, data2 in data:
                kresli_druh(e, o, d2, data2, col)
        elif druh == "krivky":
            for c in data:
                e.Display.DrawCurve(c, col, 3)
        elif druh == "brep":
            hrany, b = data
            for c in hrany + obrys(o, b, e.Viewport):
                e.Display.DrawCurve(c, col, 3)
        elif druh == "mesh":
            e.Display.DrawMeshWires(data, col, 2)
        elif druh == "bod":
            e.Display.DrawPoint(data, Rhino.Display.PointStyle.RoundSimple, 7, col)

    def zrus_zvyraznenie():
        doc = Rhino.RhinoDoc.ActiveDoc
        for k in list(zvyraznene):
            o = doc.Objects.FindId(System.Guid(k))
            if o is not None and not o.IsSelected(False):
                o.Highlight(False)
        zvyraznene.clear()

    ch_zvyrazni.CheckedChanged += lambda s, e: zvyrazni()

    # ---- náhľad v scéne
    def kresli_body_krivky(e):
        doc = Rhino.RhinoDoc.ActiveDoc
        for i, x in enumerate(stav.body_krivky):
            if x is None:
                continue
            d, pa, pb = x[:3]
            if d > 0:
                e.Display.DrawLine(rg.Line(pa, pb), C_BODY_KRIVKY, 2)
            e.Display.DrawPoint(pa, Rhino.Display.PointStyle.RoundSimple, 5, C_BODY_KRIVKY)
            e.Display.DrawPoint(pb, Rhino.Display.PointStyle.RoundSimple, 5, C_BODY_KRIVKY)
            e.Display.DrawDot((pa + pb) / 2.0, "%d: %s" % (i + 1, fmt(d, doc)), C_BODY_KRIVKY,
                              System.Drawing.Color.Black)

    def kresli(sender, e):
        if stav.body_krivky:
            kresli_body_krivky(e)
        for res, col, ch in ((stav.dmin, C_MIN, lab_min), (stav.dmax, C_MAX, lab_max)):
            if res is None or not ch.Checked:
                continue
            d, pa, pb = res[:3]
            if d > 0:
                e.Display.DrawLine(rg.Line(pa, pb), col, 2)
            e.Display.DrawPoint(pa, Rhino.Display.PointStyle.RoundSimple, 6, col)
            e.Display.DrawPoint(pb, Rhino.Display.PointStyle.RoundSimple, 6, col)
            e.Display.DrawDot((pa + pb) / 2.0, fmt(d, Rhino.RhinoDoc.ActiveDoc), col, System.Drawing.Color.White)
        doc = Rhino.RhinoDoc.ActiveDoc
        if stav.krivka is not None and dd_sposob.SelectedIndex == S_KRIVKA:
            o = doc.Objects.FindId(stav.krivka)
            if o is not None and isinstance(o.Geometry, rg.Curve):
                c = o.Geometry
                if c.PointAtStart.DistanceTo(c.PointAtEnd) > 0:
                    e.Display.DrawArrow(rg.Line(c.PointAtStart, c.PointAtEnd), C_BOD)
        for i, k in enumerate(stav.body):
            if k is not None:
                p = bod_z_kotvy(doc, k)
                if p is not None:
                    e.Display.DrawPoint(p, Rhino.Display.PointStyle.X, 7, C_BOD)
                    e.Display.Draw2dText("B%d" % (i + 1), C_BOD, p, False, 14)

    Rhino.Display.DisplayPipeline.DrawForeground += kresli

    # ---- vysvietenie: skryť originály a nakresliť zafarbené meshe
    def svieti_ids():
        """Objekty, ktoré skrývame a namiesto nich kreslíme farebnú analýzu (len tie, čo ju majú)."""
        if not (stav.svieti and stav.an):
            return set()
        return set(str(i) for i, an in zip(vsetky_ids(), stav.an) if an is not None)

    def cull(sender, e):
        try:
            if stav.svieti and stav.an and e.RhinoObject is not None and str(e.RhinoObject.Id) in svieti_ids():
                e.CullObject = True
        except Exception:
            pass

    def kresli_analyzu(sender, e):
        if not (stav.svieti and stav.an):
            return
        doc = Rhino.RhinoDoc.ActiveDoc
        col_sel = Rhino.ApplicationSettings.AppearanceSettings.SelectedObjectColor
        for oid, an in zip(vsetky_ids(), stav.an):
            if an is None:
                continue
            o = doc.Objects.FindId(oid)
            if o is None or not o.Visible:
                continue
            e.Display.DrawMeshFalseColors(an["mesh"])
            vybrany = o.IsSelected(False)
            if vybrany:
                # ako Rhino: označený objekt má hrany a izokrivky vo farbe výberu
                g = o.Geometry
                if isinstance(g, rg.Mesh):
                    e.Display.DrawMeshWires(g, col_sel)
                elif an["brep"] is not None:
                    hustota = o.Attributes.WireDensity
                    e.Display.DrawBrepWires(an["brep"], col_sel, hustota if hustota >= 0 else 1)
            elif ch_zvyrazni.Checked:
                pass    # hrany nakreslí zvýraznenie farbou skupiny
            elif stav.ukaz_hrany:
                if an["brep"] is not None:
                    e.Display.DrawBrepWires(an["brep"], System.Drawing.Color.Black, -1)
                else:
                    e.Display.DrawMeshWires(an["mesh"], System.Drawing.Color.FromArgb(60, 0, 0, 0))
        for ciary, col in nahlad_hranic:
            e.Display.DrawLines(System.Array[rg.Line](ciary), col, 3)

    def bbox_analyzy(sender, e):
        if stav.svieti and stav.an:
            for an in stav.an:
                if an is not None:
                    e.IncludeBoundingBox(an["mesh"].GetBoundingBox(False))

    Rhino.Display.DisplayPipeline.ObjectCulling += cull
    Rhino.Display.DisplayPipeline.PostDrawObjects += kresli_analyzu
    Rhino.Display.DisplayPipeline.PostDrawObjects += kresli_zvyraznenie
    Rhino.Display.DisplayPipeline.CalculateBoundingBox += bbox_analyzy

    def obnov_popisy():
        doc = Rhino.RhinoDoc.ActiveDoc
        lbl[0].Text = popis_skupiny(doc, stav.ids[0])
        lbl[1].Text = popis_skupiny(doc, stav.ids[1])
        for i in (0, 1):
            k = stav.body[i]
            if k is None:
                lbl_bod[i].Text = "○"
                lbl_bod[i].TextColor = drawing.Color.FromArgb(150, 150, 150)
                lbl_bod[i].ToolTip = "No point picked – measuring the whole group %d" % (i + 1)
            else:
                o = doc.Objects.FindId(k[0])
                lbl_bod[i].Text = "●"
                lbl_bod[i].TextColor = drawing.Color.FromArgb(30, 170, 60)
                lbl_bod[i].ToolTip = "Point picked on: " + (popis(doc, k[0]).split("  (")[0] if o else "?")
            bx[i].Enabled = k is not None

    def zmeraj(sender=None, e=None, nove_hranice=True):
        doc = Rhino.RhinoDoc.ActiveDoc
        if not kompletne():
            return
        OA, OB = objekty(0), objekty(1)
        if None in OA or None in OB:
            # zmazané objekty zo skupín vyhodíme
            stav.ids = [[o.Id for o in OA if o is not None], [o.Id for o in OB if o is not None]]
            obnov_popisy()
            if not kompletne():
                stav.dmin = stav.dmax = None
                v_min.Text = v_max.Text = "–"
                varuj("Objects of a group were deleted – set the group again.")
                doc.Views.Redraw()
                return
            OA, OB = objekty(0), objekty(1)
        status.Text = "Computing…"
        normalny_status()
        stav.body_krivky = []
        lbl_kb.Text = ""
        try:
            GA = [g for o in OA for g in casti(o)]
            GB = [g for o in OB for g in casti(o)]
            # vybraný bod nahrádza celú skupinu
            for i in (0, 1):
                k = stav.body[i]
                if k is not None and str(k[0]) not in [str(x) for x in stav.ids[i]]:
                    stav.body[i] = None
            P = [bod_z_kotvy(doc, k) if k is not None else None for k in stav.body]
            for i in (0, 1):
                if stav.body[i] is not None and P[i] is None:
                    stav.body[i] = None
            obnov_popisy()
            MA = [P[0]] if P[0] is not None else GA
            MB = [P[1]] if P[1] is not None else GB
            oba_body = P[0] is not None and P[1] is not None
            stav.body_krivky = []
            if ch_kb.Checked and P[0] is None and P[1] is None:
                if len_krivky(GA) and len_telesa(GB):
                    kr = 0
                elif len_krivky(GB) and len_telesa(GA):
                    kr = 1
                else:
                    kr = None
                if kr is None:
                    stav.dmin = stav.dmax = None
                    v_min.Text = v_max.Text = "–"
                    lbl_kb.Text = ""
                    varuj("“Points on curve”: one group must contain only curves and the other only solids, "
                          "surfaces or meshes.")
                    doc.Views.Redraw()
                    return
                K, T = (GA, GB) if kr == 0 else (GB, GA)
                sm = smer_merania()
                if sm is not None and sm.get("chyba"):
                    stav.dmin = stav.dmax = None
                    v_min.Text = v_max.Text = "–"
                    lbl_kb.Text = ""
                    varuj(sm["chyba"])
                    doc.Views.Redraw()
                    return
                if sm is None:
                    r = krivka_k_telesu(K, T, int(n_kb.Value), doc.ModelAbsoluteTolerance)
                    kde = "nearest surface"
                else:
                    r = krivka_k_telesu_smer(K, T, sm["vec"], int(n_kb.Value), doc.ModelAbsoluteTolerance)
                    kde = "projection " + sm["v"]
                if r is None:
                    stav.dmin = stav.dmax = None
                    v_min.Text = v_max.Text = "–"
                    lbl_kb.Text = ""
                    varuj("The curve does not overlap the solid %s – they must overlap when viewed in this direction."
                          % sm["v"])
                    doc.Views.Redraw()
                    return

                def otoc(x):   # (d, bod krivky, bod telesa) -> (d, bod sk.1, bod sk.2)
                    if x is None:
                        return None
                    return (x[0], x[1], x[2], 0, 0) if kr == 0 else (x[0], x[2], x[1], 0, 0)
                stav.dmin, stav.dmax = otoc(r["min"]), otoc(r["max"])
                stav.body_krivky = [otoc(x) for x in r["body"]]
                v_min.Text, v_max.Text = fmt(stav.dmin[0], doc), fmt(stav.dmax[0], doc)
                lbl_kb.Text = "Points:  " + "   ".join(
                    "%d = %s" % (i + 1, fmt(x[0], doc) if x is not None else "no overlap")
                    for i, x in enumerate(stav.body_krivky))
                mimo = sum(1 for x in stav.body_krivky if x is None)
                status.Text = ("Done.  Curve (group %d) → %s: %d points, farthest %s.%s"
                               % (kr + 1, kde, len(stav.body_krivky), fmt(stav.dmax[0], doc),
                                  ("  %d point(s) without overlap." % mimo) if mimo else ""))
                if stav.svieti:
                    spocitaj_analyzu(nove_hranice=nove_hranice)
                else:
                    stav.an = []
                doc.Views.Redraw()
                return
            sm = smer_merania()
            if sm is not None and sm.get("chyba"):
                stav.dmin = stav.dmax = None
                v_min.Text = v_max.Text = "–"
                varuj(sm["chyba"])
                doc.Views.Redraw()
                return
            if sm is not None:
                u = rg.Vector3d(sm["vec"]); u.Unitize()
                if oba_body:
                    # dva body: rozdiel v danom smere
                    pa, pb = P[0], P[1]
                    dd = (pb - pa) * u
                    pb2 = pa + u * dd
                    stav.dmin, stav.dmax = (abs(dd), pa, pb2, 0, 0), None
                    v_min.Text = fmt(stav.dmin[0], doc); v_max.Text = "–"
                    status.Text = "Done.  Difference of points B1 and B2 %s." % sm["v"]
                else:
                    if sm["k"] is not None:
                        res = osove_skupiny(MA, MB, sm["k"], doc.ModelAbsoluteTolerance)
                    else:
                        res = osove_smer(MA, MB, sm["vec"], doc.ModelAbsoluteTolerance)
                    if res is None:
                        stav.dmin = stav.dmax = None
                        v_min.Text = v_max.Text = "–"
                        varuj("The objects do not overlap %s – they must overlap when viewed in this direction."
                              % sm["v"])
                    else:
                        stav.dmin, stav.dmax = res
                        v_min.Text, v_max.Text = fmt(stav.dmin[0], doc), fmt(stav.dmax[0], doc)
                        status.Text = "Done.  Measured %s, only where the objects overlap." % sm["v"]
                if stav.svieti:
                    spocitaj_analyzu(nove_hranice=nove_hranice)
                else:
                    stav.an = []
                doc.Views.Redraw()
                return
            lbl_kb.Text = ""
            stav.dmin = shortest_skupiny(MA, MB, doc.ModelAbsoluteTolerance)
            stav.dmax = None if oba_body else longest_skupiny(MA, MB)
            v_min.Text = fmt(stav.dmin[0], doc)
            v_max.Text = "–" if stav.dmax is None else fmt(stav.dmax[0], doc)
            viac = len(MA) > 1 or len(MB) > 1

            def kto(s, k):
                if P[s] is not None:
                    return "point %d" % (s + 1)
                return "object %d" % (s + 1) if len(stav.ids[s]) == 1 else "object %d of group %d" % (k + 1, s + 1)
            pozn = ""
            if oba_body:
                pozn = "  Distance between points B1 and B2."
            elif stav.dmin[0] == 0:
                pozn = "  The objects intersect."
                if P[0] is not None or P[1] is not None:
                    pozn = "  The point lies on an object of the other group."
                elif viac:
                    pozn = "  %s and %s intersect." % (kto(0, stav.dmin[3]), kto(1, stav.dmin[4]))
            else:
                i, j = stav.dmin[3], stav.dmin[4]
                vn = vnutri(MA[i], MB[j], doc.ModelAbsoluteTolerance)
                if vn:
                    vnu, von = ((0, i), (1, j)) if vn == 1 else ((1, j), (0, i))
                    pozn = "  %s is inside: %s (measured to the wall)." % (
                        kto(*vnu).capitalize(), kto(*von))
                elif viac:
                    pozn = "  Nearest: %s and %s." % (kto(0, i), kto(1, j))
                elif P[0] is not None or P[1] is not None:
                    pozn = "  Measuring from point %s to group %s." % (("B1", 2) if P[0] is not None else ("B2", 1))
            status.Text = "Done." + pozn
            if stav.svieti:
                spocitaj_analyzu(nove_hranice=nove_hranice)
            else:
                stav.an = []   # prepočíta sa, až keď zapneš Vysvietiť
        except Exception as ex:
            status.Text = "Error: %s" % ex
        doc.Views.Redraw()

    # ---- automatický prepočet po presune / zmene objektu
    zmena = [False]
    ch_auto = forms.CheckBox()
    ch_auto.Text = "Recompute automatically after moving"
    ch_auto.Checked = True

    def sledovane():
        s_ = set(str(i) for i in vsetky_ids())
        if stav.krivka is not None and dd_sposob.SelectedIndex == S_KRIVKA:
            s_.add(str(stav.krivka))
        return s_

    def na_zmenu(sender, e):
        try:
            if str(e.ObjectId) in sledovane():
                zmena[0] = True
        except Exception:
            pass

    posl_idle = [0]

    def na_idle(sender, e):
        # Idle beží desiatky krát za sekundu – kontrolujeme najviac 5× za sekundu
        teraz = System.Environment.TickCount
        if 0 <= teraz - posl_idle[0] < 200:
            return
        posl_idle[0] = teraz
        try:
            kontrola_kamery()
        except Exception:
            pass
        normalny_status()
        if not zmena[0] or not kompletne():
            return
        if Rhino.Commands.Command.InCommand():
            return  # počkaj, kým príkaz (Move, gumball…) skončí
        zmena[0] = False
        if not ch_auto.Checked:
            status.Text = "An object changed – click Recompute."
            return
        zmeraj(nove_hranice=False)
        if status.Text.startswith("Done"):
            status.Text = "Recomputed after move." + status.Text[len("Done."):]

    Rhino.RhinoDoc.ReplaceRhinoObject += na_zmenu
    Rhino.RhinoDoc.AddRhinoObject += na_zmenu
    Rhino.RhinoDoc.UndeleteRhinoObject += na_zmenu
    Rhino.RhinoDoc.DeleteRhinoObject += na_zmenu
    Rhino.RhinoApp.Idle += na_idle

    # ---- vysvietenie: ovládanie
    KROKY = 1000
    rozsah = [0.0, 1.0]       # rozsah posuvníkov
    ticho = [False]           # aby sa posuvník a číslo navzájom necyklili

    def nstep(val):
        n = forms.NumericStepper()
        n.DecimalPlaces = 3
        n.Increment = 0.1
        n.Value = val
        n.Width = 90
        return n

    def slider():
        sl = forms.Slider()
        sl.MinValue, sl.MaxValue = 0, KROKY
        sl.Width = 200
        return sl

    n_lo, n_hi = nstep(0.0), nstep(0.0)
    s_lo, s_hi = slider(), slider()
    p_blizko = lab("–", align=forms.TextAlignment.Right)
    p_norma = lab("–", align=forms.TextAlignment.Right)
    p_daleko = lab("–", align=forms.TextAlignment.Right)
    rozsah_lab = lab("")
    ch_svieti = forms.CheckBox(); ch_svieti.Text = "Colour surfaces"
    ch_plynule = forms.CheckBox(); ch_plynule.Text = "Smooth gradient within range"
    ch_hrany = forms.CheckBox(); ch_hrany.Text = "Show edges"; ch_hrany.Checked = True
    dd_hustota = forms.DropDown()
    for nazov, _ in HUSTOTY:
        dd_hustota.Items.Add(nazov)
    dd_hustota.SelectedIndex = 1

    def val_to_sl(v):
        a, b = rozsah
        return int(round((v - a) / max(b - a, 1e-9) * KROKY))

    def sl_to_val(i):
        a, b = rozsah
        return a + (b - a) * i / float(KROKY)

    def percent(x, spolu):
        return ("%.1f %%" % (100.0 * x / spolu)) if spolu > 0 else "–"

    # ---- hraničné krivky na hodnotách Min / Max
    ch_hranice = forms.CheckBox(); ch_hranice.Text = "Boundary curves on:"
    dd_hranice = forms.DropDown()
    for t in ("group 1", "group 2", "both groups"):
        dd_hranice.Items.Add(t)
    dd_hranice.SelectedIndex = 0
    nahlad_hranic = []   # [(zoznam Line, farba)]

    def an_hranic():
        """Analýzy objektov zo zvolenej skupiny (stav.an = najprv skupina 1, potom 2)."""
        n1 = len(stav.ids[0])
        vyb = dd_hranice.SelectedIndex
        out = []
        for i, an in enumerate(stav.an):
            if an is None:
                continue
            sk = 0 if i < n1 else 1
            if vyb == 2 or vyb == sk:
                out.append((an, sk))
        return out

    def hodnoty_hranic():
        lo, hi = n_lo.Value, n_hi.Value
        if lo > hi:
            lo, hi = hi, lo
        return ((lo, FARBA_BLIZKO, "min"), (hi, FARBA_DALEKO, "max"))

    def obnov_hranice():
        del nahlad_hranic[:]
        if not (ch_hranice.Checked and stav.svieti and stav.an):
            return
        for L, col, _ in hodnoty_hranic():
            ciary = []
            for an, _sk in an_hranic():
                ciary.extend(rg.Line(b0[0], b1[0]) for b0, b1 in izociary(an, L))
            if ciary:
                nahlad_hranic.append((ciary, col))

    def prepni_hranice(sender=None, e=None):
        if ch_hranice.Checked and not ch_svieti.Checked:
            ch_svieti.Checked = True      # hranice sa počítajú z vysvietenia
        obnov_hranice()
        Rhino.RhinoDoc.ActiveDoc.Views.Redraw()

    ch_hranice.CheckedChanged += prepni_hranice
    dd_hranice.SelectedIndexChanged += prepni_hranice

    def vloz_hranice(sender, e):
        doc = Rhino.RhinoDoc.ActiveDoc
        if not (stav.svieti and stav.an):
            varuj("Boundary curves come from the surface colouring – turn on “Colour surfaces”.")
            return
        tol = doc.ModelAbsoluteTolerance
        status.Text = "Computing boundary curves…"
        li = doc.Layers.FindByFullPath(LAYER, -1)
        if li < 0:
            li = doc.Layers.Add(LAYER, C_MIN)
        sk_txt = ("group 1", "group 2", "both groups")[dd_hranice.SelectedIndex]
        sn = doc.BeginUndoRecord("Bake boundary curves")
        pocet = 0
        for L, col, nazov in hodnoty_hranic():
            for an, sk in an_hranic():
                for c in hranicne_krivky(an, L, tol):
                    at = Rhino.DocObjects.ObjectAttributes()
                    at.LayerIndex = li
                    at.ColorSource = Rhino.DocObjects.ObjectColorSource.ColorFromObject
                    at.ObjectColor = col
                    at.Name = "boundary %s %s (group %d)" % (nazov, fmt(L, doc), sk + 1)
                    doc.Objects.AddCurve(c, at)
                    pocet += 1
        doc.EndUndoRecord(sn)
        if pocet:
            status.Text = "Baked %d boundary curve(s) to layer “%s” (%s)." % (pocet, LAYER, sk_txt)
        else:
            varuj("No boundary on the chosen group – Min and Max are outside the range of distances on the surfaces.")
        doc.Views.Redraw()

    b_hranice = btn("Bake curves", vloz_hranice)

    def prefarbi():
        obnov_hranice()
        if not stav.an:
            return
        lo, hi = n_lo.Value, n_hi.Value
        if lo > hi:
            lo, hi = hi, lo
        sb = sn = sd = 0.0
        for an in stav.an:
            if an is not None:
                a, b, c = zafarbi(an, lo, hi, bool(ch_plynule.Checked))
                sb += a; sn += b; sd += c
        spolu = sb + sn + sd
        p_blizko.Text, p_norma.Text, p_daleko.Text = percent(sb, spolu), percent(sn, spolu), percent(sd, spolu)
        Rhino.RhinoDoc.ActiveDoc.Views.Redraw()

    def spocitaj_analyzu(nove_hranice=False):
        doc = Rhino.RhinoDoc.ActiveDoc
        if not kompletne():
            return
        OA, OB = objekty(0), objekty(1)
        if None in OA or None in OB:
            return
        GA = [g for o in OA for g in casti(o)]
        GB = [g for o in OB for g in casti(o)]
        bb = rg.BoundingBox.Empty
        for g in GA + GB:
            bb.Union(bbox(to_geom(g)))
        delenie = HUSTOTY[max(dd_hustota.SelectedIndex, 0)][1]
        # každý objekt sa farbí podľa vzdialenosti k najbližšiemu objektu z druhej skupiny
        # (blok = jeho spojené telesá / mesh)
        HA, HB = [hlavna_cast(o) for o in OA], [hlavna_cast(o) for o in OB]
        stav.an = ([analyza_mesh(g, GB, delenie, bb.Diagonal.Length) if g is not None else None for g in HA] +
                   [analyza_mesh(g, GA, delenie, bb.Diagonal.Length) if g is not None else None for g in HB])
        vsetky = [d for an in stav.an if an is not None for d in an["d"]]
        if not vsetky:
            stav.an = []
            status.Text = "Only surfaces, solids and meshes can be coloured."
            return
        dmin, dmax = min(vsetky), max(vsetky)
        okraj = max((dmax - dmin) * 0.1, 0.01)
        rozsah[0], rozsah[1] = max(0.0, dmin - okraj), dmax + okraj
        rozsah_lab.Text = "On surfaces: %s – %s" % (fmt(dmin, doc).rsplit(" ", 1)[0], fmt(dmax, doc))
        ticho[0] = True
        if nove_hranice or n_hi.Value <= 0:
            n_lo.Value, n_hi.Value = round(dmin, 3), round(dmax, 3)
        s_lo.Value, s_hi.Value = val_to_sl(n_lo.Value), val_to_sl(n_hi.Value)
        ticho[0] = False
        prefarbi()

    def zo_slidera(n, sl):
        def h(sender, e):
            if ticho[0]:
                return
            ticho[0] = True
            n.Value = round(sl_to_val(sl.Value), 3)
            ticho[0] = False
            prefarbi()
        return h

    def z_cisla(n, sl):
        def h(sender, e):
            if ticho[0]:
                return
            ticho[0] = True
            sl.Value = min(max(val_to_sl(n.Value), 0), KROKY)
            ticho[0] = False
            prefarbi()
        return h

    s_lo.ValueChanged += zo_slidera(n_lo, s_lo)
    s_hi.ValueChanged += zo_slidera(n_hi, s_hi)
    n_lo.ValueChanged += z_cisla(n_lo, s_lo)
    n_hi.ValueChanged += z_cisla(n_hi, s_hi)

    def prepni_svieti(sender, e):
        stav.svieti = bool(ch_svieti.Checked)
        if stav.svieti and not stav.an:
            spocitaj_analyzu(nove_hranice=True)
        Rhino.RhinoDoc.ActiveDoc.Views.Redraw()

    def prepni_hrany(sender, e):
        stav.ukaz_hrany = bool(ch_hrany.Checked)
        Rhino.RhinoDoc.ActiveDoc.Views.Redraw()

    ch_svieti.CheckedChanged += prepni_svieti
    ch_plynule.CheckedChanged += lambda s, e: prefarbi()
    ch_hrany.CheckedChanged += prepni_hrany
    dd_hustota.SelectedIndexChanged += lambda s, e: spocitaj_analyzu() if stav.an else None

    POVOLENE = (rg.Brep, rg.Extrusion, rg.Mesh, rg.SubD, rg.Curve, rg.Point, rg.Surface,
                rg.InstanceReferenceGeometry)

    def vyber(idx, pridat=False):
        """Zoberie objekty, ktoré sú práve označené v Rhine (normálny výber myšou).
        pridat=True -> pridá ich k objektom, ktoré už v skupine sú."""
        def handler(sender, e):
            doc = Rhino.RhinoDoc.ActiveDoc
            oznacene = list(doc.Objects.GetSelectedObjects(False, False))
            nove, zle = [], 0
            for o in oznacene:
                if isinstance(o.Geometry, POVOLENE):
                    if str(o.Id) not in [str(x) for x in nove]:
                        nove.append(o.Id)
                else:
                    zle += 1
            if not nove:
                varuj("First select objects in Rhino (click them), then press “%s”."
                      % ("+" if pridat else "Set"))
                return
            if stav.krivka is not None:
                nove = [x for x in nove if str(x) != str(stav.krivka)]
            if pridat:
                uz = set(str(x) for x in stav.ids[idx])
                nove_navyse = [x for x in nove if str(x) not in uz]
                if not nove_navyse and nove:
                    varuj("The selected objects are already in group %d." % (idx + 1))
                    return
                nove = list(stav.ids[idx]) + nove_navyse
            druha = set(str(x) for x in stav.ids[1 - idx])
            spolocne = [x for x in nove if str(x) in druha]
            nove = [x for x in nove if str(x) not in druha]
            if not nove:
                varuj("These objects are already in group %d – select others." % (2 - idx))
                return
            stav.ids[idx] = nove
            if not pridat:
                stav.body[idx] = None
            stav.dmin = stav.dmax = None
            stav.an = []
            v_min.Text = v_max.Text = "–"
            obnov_popisy()
            # odznačíme, aby sa dala hneď označiť druhá skupina
            doc.Objects.UnselectAll()
            oznac_merane()
            if kompletne():
                zmeraj()
                if spolocne:
                    status.Text += "  (%d object(s) were already in group %d, skipped)" % (len(spolocne), 2 - idx)
                if zle:
                    status.Text += "  (%d unsupported object(s) skipped)" % zle
            else:
                status.Text = "Group %d set. Now select objects for group %d and press its button." % (
                    idx + 1, 2 - idx)
        return handler

    def vycisti(idx):
        def handler(sender, e):
            stav.ids[idx] = []
            stav.body[idx] = None
            stav.body_krivky = []
            lbl_kb.Text = ""
            stav.dmin = stav.dmax = None
            stav.an = []
            del nahlad_hranic[:]
            v_min.Text = v_max.Text = "–"
            obnov_popisy()
            oznac_merane()
            status.Text = "Group %d cleared. Select objects and press “Set”." % (idx + 1)
        return handler

    # ---- bod na objekte skupiny
    def najdi_bod(geoms, pt, vp, wx, wy):
        """Bod pod kurzorom na objektoch skupiny -> (bod, index objektu) alebo None."""
        doc = Rhino.RhinoDoc.ActiveDoc
        tol = doc.ModelAbsoluteTolerance
        I = rg.Intersect.Intersection
        PX = 10.0   # citlivosť na krivky a body v pixeloch
        # 1) Rhino osnap (koniec, stred, …) trafil objekt -> berieme presne ten bod
        for i, g in enumerate(geoms):
            try:
                q = closest(g, pt)
                if q.DistanceTo(pt) <= tol * 10:
                    return q, i
            except Exception:
                pass
        # 2) lúč z kamery cez kurzor
        ok, line = vp.GetFrustumLine(float(wx), float(wy))
        if not ok:
            return None
        # GetFrustumLine ide od ZADNEJ roviny ku kamere – otočíme ho, aby sme brali prvú (viditeľnú)
        # plochu od kamery, nie zadnú stranu telesa
        cam = vp.CameraLocation
        if line.From.DistanceTo(cam) > line.To.DistanceTo(cam):
            line = rg.Line(line.To, line.From)
        lc = rg.LineCurve(line)
        best = None    # (hĺbka, bod, i, priorita)

        def pix(q):
            s = vp.WorldToClient(q)
            return ((s.X - wx) ** 2 + (s.Y - wy) ** 2) ** 0.5

        for i, g in enumerate(geoms):
            try:
                kand = []
                if isinstance(g, rg.Point3d):
                    if pix(g) <= PX:
                        kand.append((g, 1))
                elif isinstance(g, rg.Curve):
                    ok2, q, _ = g.ClosestPoints(lc)
                    if ok2 and pix(q) <= PX:
                        kand.append((q, 1))
                elif isinstance(g, rg.Brep):
                    ok2, _c, pts = I.CurveBrep(lc, g, tol)
                    if ok2:
                        kand.extend((q, 0) for q in pts)
                elif isinstance(g, rg.Mesh):
                    r = I.MeshLine(g, line)
                    if isinstance(r, tuple):
                        r = r[0]
                    kand.extend((q, 0) for q in (r or []))
                for q, pr in kand:
                    h = line.From.DistanceTo(q)
                    if pr:
                        h -= tol * 100   # krivky a body majú prednosť pred plochou, na ktorej ležia
                    if best is None or h < best[0]:
                        best = (h, q, i)
            except Exception:
                pass
        return (best[1], best[2]) if best else None

    def vyber_bod(idx):
        """Beží vo vnútri Rhino príkazu (RunPythonScript) – inak by GetPoint na Macu nečakal."""
        doc = Rhino.RhinoDoc.ActiveDoc
        OA = [o for o in objekty(idx) if o is not None]
        if not OA:
            status.Text = "Set group %d first, then pick a point on it." % (idx + 1)
            return
        vlastnik = [(o, ci, g) for o in OA for ci, g in enumerate(casti(o))]
        geoms = [to_geom(g) for o, ci, g in vlastnik]
        druhe_k = stav.body[1 - idx]
        if druhe_k is not None:
            ciel = [bod_z_kotvy(doc, druhe_k)]
        else:
            ciel = [to_geom(g) for o in objekty(1 - idx) if o is not None for g in casti(o)]
        ciel = [c for c in ciel if c is not None]
        akt = [None]

        gp = Rhino.Input.Custom.GetPoint()
        gp.SetCommandPrompt("Point on an object of group %d (Enter = whole group)" % (idx + 1))
        gp.AcceptNothing(True)

        def pohyb(sender, e):
            try:
                wp = e.WindowPoint
                akt[0] = najdi_bod(geoms, e.Point, e.Viewport, wp.X, wp.Y)
            except Exception:
                akt[0] = None

        def kresli_bod(sender, e):
            if akt[0] is None:
                return
            p = akt[0][0]
            e.Display.DrawPoint(p, Rhino.Display.PointStyle.RoundControlPoint, 6, C_BOD)
            # živý náhľad najkratšej vzdialenosti
            best = None
            for c in ciel:
                try:
                    q = closest(c, p)
                    if best is None or p.DistanceTo(q) < best[0]:
                        best = (p.DistanceTo(q), q)
                except Exception:
                    pass
            if best is not None:
                e.Display.DrawLine(rg.Line(p, best[1]), C_MIN, 1)
                e.Display.DrawDot((p + best[1]) / 2.0, fmt(best[0], doc), C_MIN, System.Drawing.Color.White)

        gp.MouseMove += pohyb
        gp.DynamicDraw += kresli_bod
        r = gp.Get()
        if r == Rhino.Input.GetResult.Nothing:
            stav.body[idx] = None
            status.Text = "Point %d cleared – measuring the whole group %d." % (idx + 1, idx + 1)
        elif r == Rhino.Input.GetResult.Point:
            vp = gp.View().ActiveViewport
            w = gp.Point2d()
            hit = najdi_bod(geoms, gp.Point(), vp, w.X, w.Y) or akt[0]
            if hit is None:
                status.Text = "The point is not on an object of group %d – try again." % (idx + 1)
                return
            p, i = hit
            o_i, ci, g_i = vlastnik[i]
            stav.body[idx] = kotva_bodu(o_i.Id, g_i, p, ci)
        else:
            return
        obnov_popisy()
        if kompletne():
            zmeraj(nove_hranice=False)
        doc.Views.Redraw()

    def spusti_vyber_bodu(idx):
        def handler(sender, e):
            if not stav.ids[idx]:
                status.Text = "Set group %d first, then pick a point on it." % (idx + 1)
                return
            if Rhino.Commands.Command.InCommand():
                status.Text = "Finish the running command first (Esc)."
                return
            sc.sticky[STICKY + "_bod"] = idx
            status.Text = "Click a point on an object of group %d (Enter = whole group)." % (idx + 1)
            Rhino.RhinoApp.RunScript('! _-RunPythonScript "%s"' % SUBOR, False)
        return handler

    def zrus_bod(idx):
        def handler(sender, e):
            stav.body[idx] = None
            obnov_popisy()
            if kompletne():
                zmeraj(nove_hranice=False)
            Rhino.RhinoDoc.ActiveDoc.Views.Redraw()
        return handler

    def oznac_merane():
        """Obnoví trvalé zvýraznenie (ak je zapnuté)."""
        zvyrazni(prekresli=False)
        Rhino.RhinoDoc.ActiveDoc.Views.Redraw()

    def vloz(sender, e):
        doc = Rhino.RhinoDoc.ActiveDoc
        if stav.dmin is None:
            return
        li = doc.Layers.FindByFullPath(LAYER, -1)
        if li < 0:
            li = doc.Layers.Add(LAYER, C_MIN)
        sn = doc.BeginUndoRecord("Bake distances")
        for res, col, nazov, ch in ((stav.dmin, C_MIN, "shortest", lab_min), (stav.dmax, C_MAX, "longest", lab_max)):
            if res is None or not ch.Checked:
                continue
            d, pa, pb = res[:3]
            at = Rhino.DocObjects.ObjectAttributes()
            at.LayerIndex = li
            at.ColorSource = Rhino.DocObjects.ObjectColorSource.ColorFromObject
            at.ObjectColor = col
            at.Name = "%s %s" % (nazov, fmt(d, doc))
            if d > 0:
                doc.Objects.AddLine(pa, pb, at)
            doc.Objects.AddPoint(pa, at)
            doc.Objects.AddPoint(pb, at)
            doc.Objects.AddTextDot(rg.TextDot("%s: %s" % (nazov, fmt(d, doc)), (pa + pb) / 2.0), at)
        for i, x in enumerate(stav.body_krivky):
            if x is None:
                continue
            d, pa, pb = x[:3]
            at = Rhino.DocObjects.ObjectAttributes()
            at.LayerIndex = li
            at.ColorSource = Rhino.DocObjects.ObjectColorSource.ColorFromObject
            at.ObjectColor = C_BODY_KRIVKY
            at.Name = "point %d %s" % (i + 1, fmt(d, doc))
            if d > 0:
                doc.Objects.AddLine(pa, pb, at)
            doc.Objects.AddPoint(pa, at)
            doc.Objects.AddPoint(pb, at)
            doc.Objects.AddTextDot(rg.TextDot("%d: %s" % (i + 1, fmt(d, doc)), (pa + pb) / 2.0), at)
        doc.EndUndoRecord(sn)
        status.Text = "Baked to layer “%s”." % LAYER
        doc.Views.Redraw()

    def zatvorene(sender, e):
        try:
            Rhino.Display.DisplayPipeline.DrawForeground -= kresli
            Rhino.Display.DisplayPipeline.ObjectCulling -= cull
            Rhino.Display.DisplayPipeline.PostDrawObjects -= kresli_analyzu
            Rhino.Display.DisplayPipeline.PostDrawObjects -= kresli_zvyraznenie
            Rhino.Display.DisplayPipeline.CalculateBoundingBox -= bbox_analyzy
        except Exception:
            pass
        try:
            Rhino.RhinoDoc.ReplaceRhinoObject -= na_zmenu
            Rhino.RhinoDoc.AddRhinoObject -= na_zmenu
            Rhino.RhinoDoc.UndeleteRhinoObject -= na_zmenu
            Rhino.RhinoDoc.DeleteRhinoObject -= na_zmenu
            Rhino.RhinoApp.Idle -= na_idle
        except Exception:
            pass
        try:
            zrus_zvyraznenie()
        except Exception:
            pass
        # pri zatváraní Rhina nesmie nič vyhodiť chybu – inak Rhino na Macu spadne
        try:
            sc.sticky.pop(STICKY, None)
            sc.sticky.pop(STICKY + "_api", None)
            sc.sticky.pop(STICKY + "_bod", None)
        except Exception:
            pass
        try:
            d = Rhino.RhinoDoc.ActiveDoc
            if d is not None:
                d.Views.Redraw()
        except Exception:
            pass

    f.Closed += zatvorene

    # ---- rozloženie
    SEDA = drawing.Color.FromArgb(140, 140, 140)

    def maly(l, farba=SEDA):
        l.Font = drawing.Font(l.Font.Family, max(l.Font.Size - 1, 9))
        if farba is not None:
            l.TextColor = farba
        return l

    def stvorcek(col, w=14, h=14):
        d = forms.Panel()
        d.Size = drawing.Size(w, h)
        d.BackgroundColor = drawing.Color.FromArgb(col.R, col.G, col.B)
        return d

    def bunka(c, scale=False):
        return forms.TableCell(c, scale)

    def tabulka(riadky, spacing=(8, 6), padding=None):
        t = forms.TableLayout()
        t.Spacing = drawing.Size(*spacing)
        if padding is not None:
            t.Padding = drawing.Padding(*padding)
        for r in riadky:
            t.Rows.Add(forms.TableRow(*[c if isinstance(c, forms.TableCell) else bunka(c) for c in r]))
        return t

    def stlpec(prvky, spacing=6, padding=None):
        t = forms.TableLayout()
        t.Spacing = drawing.Size(0, spacing)
        if padding is not None:
            t.Padding = drawing.Padding(*padding)
        for c in prvky:
            t.Rows.Add(forms.TableRow(bunka(c, True)))
        return t

    def ramcek(nazov, obsah):
        g = forms.GroupBox()
        g.Text = nazov
        g.Content = obsah
        return g

    # -- 1) objekty
    b1 = btn("Set", vyber(0))
    b2 = btn("Set", vyber(1))
    bb1 = btn("Point", spusti_vyber_bodu(0))
    bb2 = btn("Point", spusti_vyber_bodu(1))
    bplus = [btn("+", vyber(0, pridat=True)), btn("+", vyber(1, pridat=True))]
    bclr = [btn("🗑", vycisti(0)), btn("🗑", vycisti(1))]
    for i, (b, bb) in enumerate(((b1, bb1), (b2, bb2))):
        b.Width, bb.Width = 84, 56
        b.ToolTip = "Group %d = the objects currently selected in Rhino (replaces the current ones)" % (i + 1)
        bb.ToolTip = "Pick a point on an object of group %d (measures from the point instead of the whole group)" % (i + 1)
        bplus[i].Width = bclr[i].Width = 34
        bplus[i].ToolTip = "Add the selected objects to group %d (keeps the ones already there)" % (i + 1)
        bclr[i].ToolTip = "Clear group %d" % (i + 1)
        bx[i].Click += zrus_bod(i)
        lbl_bod[i].Font = drawing.Font(lbl_bod[i].Font.Family, lbl_bod[i].Font.Size + 4)
        lbl_bod[i].Width = 18
        lbl_bod[i].TextAlignment = forms.TextAlignment.Center
        lbl[i].Wrap = forms.WrapMode.Word
        maly(lbl[i], None)

    def skupina_blok(i, b, bb):
        nadpis = lab("Group %d" % (i + 1), bold=True)
        nadpis.Width = 76
        hore_ = tabulka([[stvorcek(C_SK[i], 12, 12), nadpis, b, bplus[i], bclr[i], bunka(lab(), True),
                          bb, lbl_bod[i], bx[i]]], spacing=(6, 0))
        popis_ = tabulka([[bunka(lab(), False), bunka(lbl[i], True)]], spacing=(0, 0))
        popis_.Padding = drawing.Padding(18, 0, 0, 0)
        return stlpec([hore_, popis_], spacing=3)

    objekty_box = ramcek("Objects", stlpec([skupina_blok(0, b1, bb1), skupina_blok(1, b2, bb2)],
                                           spacing=10, padding=(10, 8)))

    # -- 2) spôsob merania
    dd_sposob.SelectedIndexChanged += zmena_sposobu
    krivka_tab = tabulka([[b_krivka, bunka(maly(lbl_krivka), True)]], spacing=(10, 0))
    kb_tab = tabulka([[ch_kb, bunka(lab(), True), maly(lab("Points:"), None), n_kb]], spacing=(8, 0))
    sposob_box = ramcek("Measuring mode", stlpec([dd_sposob, krivka_tab, kb_tab], spacing=8, padding=(10, 8)))

    # -- 3) výsledok
    for v, col in ((v_min, C_MIN), (v_max, C_MAX)):
        v.Font = drawing.Font(v.Font.Family, v.Font.Size + 3, drawing.FontStyle.Bold)
    vysl_tab = tabulka([
        [stvorcek(C_MIN, 4, 18), bunka(lab_min, True), v_min],
        [stvorcek(C_MAX, 4, 18), bunka(lab_max, True), v_max],
    ], spacing=(10, 8))
    lbl_kb.TextColor = drawing.Color.FromArgb(C_BODY_KRIVKY.R, C_BODY_KRIVKY.G, C_BODY_KRIVKY.B)
    maly(lbl_kb, None)
    lbl_kb.Visible = False
    vysl_box = ramcek("Result", stlpec([vysl_tab, lbl_kb], spacing=8, padding=(10, 8)))

    def prepni_kb(sender, e):
        if kompletne():
            zmeraj(nove_hranice=False)
        else:
            stav.body_krivky = []
            Rhino.RhinoDoc.ActiveDoc.Views.Redraw()
    ch_kb.CheckedChanged += prepni_kb
    n_kb.ValueChanged += lambda s, e: zmeraj(nove_hranice=False) if (ch_kb.Checked and kompletne()) else None

    # -- 4) vysvietenie (podrobnosti len keď je zapnuté)
    sv = tabulka([
        [maly(lab("Min"), None), n_lo, bunka(s_lo, True)],
        [maly(lab("Max"), None), n_hi, bunka(s_hi, True)],
    ], spacing=(8, 6))
    leg = tabulka([
        [stvorcek(FARBA_BLIZKO), bunka(lab("too close  (< min)"), True), p_blizko],
        [stvorcek(FARBA_NORMA), bunka(lab("within range"), True), p_norma],
        [stvorcek(FARBA_DALEKO), bunka(lab("too far  (> max)"), True), p_daleko],
    ], spacing=(8, 4))
    volby = tabulka([[ch_plynule, ch_hrany, bunka(lab(), True)]], spacing=(16, 0))
    hranice_tab = tabulka([[ch_hranice, dd_hranice, bunka(lab(), True), b_hranice]], spacing=(8, 0))
    sv_detail = stlpec([sv, maly(rozsah_lab), leg, volby, hranice_tab], spacing=8)
    hore = tabulka([[ch_svieti, bunka(lab(), True), maly(lab("Density:"), None), dd_hustota]], spacing=(8, 0))
    sv_box = ramcek("Surface colouring", stlpec([hore, sv_detail], spacing=10, padding=(10, 8)))

    # -- 5) voľby a tlačidlá
    ch_auto.Text = "Recompute after move"
    ch_zvyrazni.Text = "Highlight in group colour"
    ch_zvyrazni.ToolTip = "Measured objects: group 1 orange, group 2 teal (not yellow like a selection)"
    volby_spodok = tabulka([[ch_auto, ch_zvyrazni, bunka(lab(), True)]], spacing=(18, 0))

    b_prep, b_vloz, b_zavri = btn("Recompute", zmeraj), btn("Bake to scene", vloz), btn("Close", lambda s, e: f.Close())

    def spusti_pravitko(druh):
        def handler(sender, e):
            if Rhino.Commands.Command.InCommand():
                status.Text = "Finish the running command first (Esc)."
                return
            sc.sticky[STICKY + druh] = True
            Rhino.RhinoApp.RunScript('! _-RunPythonScript "%s"' % SUBOR, False)
        return handler

    b_prav = btn("Camera", spusti_pravitko("_pravitko"))
    b_prav.ToolTip = "Camera ruler – distance between two points as you see it in the view (not in 3D)"
    b_prav3 = btn("3D point to point", spusti_pravitko("_pravitko3d"))
    b_prav3.ToolTip = "3D ruler – point on an object ↔ point on another object; the Bake option adds them to the scene"
    b_prav.Width, b_prav3.Width = 110, 140
    pravitka = tabulka([[lab("Ruler:"), b_prav, b_prav3, bunka(lab(), True)]], spacing=(8, 0))
    b_prep.Width, b_vloz.Width, b_zavri.Width = 110, 140, 100
    spodok = tabulka([[b_prep, b_vloz, bunka(forms.Panel(), True), b_zavri]], spacing=(8, 0))

    hlavny = forms.TableLayout()
    hlavny.Spacing = drawing.Size(0, 10)
    for c in (objekty_box, sposob_box, vysl_box, sv_box, volby_spodok, pravitka, status_obal):
        hlavny.Rows.Add(forms.TableRow(bunka(c, True)))
    # pružný priestor – keď je okno vyššie, voľné miesto ide sem a tlačidlá ostanú dole
    pruzina = forms.TableRow(bunka(forms.Panel(), True))
    pruzina.ScaleHeight = True
    hlavny.Rows.Add(pruzina)
    hlavny.Rows.Add(forms.TableRow(bunka(spodok, True)))
    f.Content = hlavny
    SIRKA = 540
    REZERVA = 36   # na Macu sú tlačidlá a skupiny vyššie, než hlási výpočet – radšej miesto navyše

    def vyska_obsahu(sirka):
        return int(hlavny.GetPreferredSize(drawing.SizeF(float(sirka - 24), float("inf"))).Height) + 24 + REZERVA

    def prisposob(zmensit=True):
        """Výška okna podľa obsahu (skryté časti sa nepočítajú)."""
        try:
            cs = f.ClientSize
            w = cs.Width if cs.Width > 0 else SIRKA
            h = vyska_obsahu(w)
            f.MinimumSize = drawing.Size(SIRKA, h)
            if h > cs.Height or zmensit:
                f.ClientSize = drawing.Size(w, h)
        except Exception:
            pass

    def dorovnaj_velkost(sender=None, e=None):
        prisposob(zmensit=False)

    def viditelnost(sender=None, e=None):
        i = dd_sposob.SelectedIndex
        krivka_tab.Visible = i == S_KRIVKA
        sv_detail.Visible = bool(ch_svieti.Checked)
        lbl_kb.Visible = bool(lbl_kb.Text)
        prisposob(zmensit=True)

    dd_sposob.SelectedIndexChanged += viditelnost
    ch_svieti.CheckedChanged += viditelnost
    lbl_kb.TextChanged += viditelnost
    viditelnost()
    try:
        f.ClientSize = drawing.Size(SIRKA, vyska_obsahu(SIRKA))
    except Exception:
        f.Width = SIRKA

    for l in (status, rozsah_lab, lbl[0], lbl[1], lbl_krivka):
        l.TextChanged += dorovnaj_velkost

    obnov_popisy()
    sc.sticky[STICKY] = f
    # prístup zvonka (testovanie cez MCP)
    sc.sticky[STICKY + "_api"] = {"stav": stav, "zmeraj": zmeraj, "obnov": obnov_popisy,
                                  "status": status, "v_min": v_min, "v_max": v_max,
                                  "oznac": oznac_merane, "popisy": lbl, "b1": b1, "b2": b2,
                                  "ch_svieti": ch_svieti, "n_lo": n_lo, "n_hi": n_hi,
                                  "vyber_bod": vyber_bod, "najdi_bod": najdi_bod, "bb1": bb1, "bb2": bb2, "sposob": dd_sposob, "b_krivka": b_krivka, "status_obal": status_obal,
                                  "ch_hranice": ch_hranice, "dd_hranice": dd_hranice, "b_hranice": b_hranice,
                                  "nahlad_hranic": nahlad_hranic, "ch_min": lab_min, "ch_max": lab_max,
                                  "bplus": bplus, "bclr": bclr, "ch_zvyrazni": ch_zvyrazni,
                                  "ch_kb": ch_kb, "n_kb": n_kb, "lbl_kb": lbl_kb}
    f.Show()
    if Rhino.Runtime.HostUtils.RunningOnOSX:
        try:
            f.ControlObject.HidesOnDeactivate = True
        except Exception:
            pass
    return f


if __name__ == "__main__":
    _prav = sc.sticky.pop(STICKY + "_pravitko", None)
    _prav3 = sc.sticky.pop(STICKY + "_pravitko3d", None)
    _idx = sc.sticky.pop(STICKY + "_bod", None)
    _api = sc.sticky.get(STICKY + "_api")
    if _idx is not None and _api is not None and sc.sticky.get(STICKY) is not None:
        _api["vyber_bod"](_idx)    # spustené tlačidlom „Bod zo skupiny …“
    elif _prav:
        pravitko()                 # tlačidlo „Na kameru“ alebo príkaz Pravitko (pravitko.py)
    elif _prav3:
        pravitko3d()               # tlačidlo „3D medzi bodmi“ alebo príkaz Pravitko3D (pravitko3d.py)
    else:
        otvor_okno()
