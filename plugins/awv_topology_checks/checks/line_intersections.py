"""Bepaal de XY-locaties van echte kruisingen, aanrakingen en zelfoverlap.

Deze analyse is per lijnonderdeel; aangrenzende segmenten worden overgeslagen.
Bij collineaire overlap worden beide grenspunten gerapporteerd.
"""
from qgis.core import QgsWkbTypes


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _segment_relation(a, b, c, d):
    r = (b[0]-a[0], b[1]-a[1]); s = (d[0]-c[0], d[1]-c[1])
    q = (c[0]-a[0], c[1]-a[1]); den = _cross(r, s)
    if den == 0:
        if _cross(q, r) != 0:
            return []
        axis = 0 if abs(r[0]) >= abs(r[1]) else 1
        if r[axis] == 0:
            return []
        lo = max(0., min((c[axis]-a[axis])/r[axis], (d[axis]-a[axis])/r[axis]))
        hi = min(1., max((c[axis]-a[axis])/r[axis], (d[axis]-a[axis])/r[axis]))
        if lo > hi:
            return []
        points = [(a[0]+t*r[0], a[1]+t*r[1]) for t in (lo, hi)]
        return [('zelfoverlap' if lo < hi else 'zelfaanraking', p) for p in dict.fromkeys(points)]
    t = _cross(q, s) / den; u = _cross(q, r) / den
    if 0 <= t <= 1 and 0 <= u <= 1:
        kind = 'zelfkruising' if 0 < t < 1 and 0 < u < 1 else 'zelfaanraking'
        return [(kind, (a[0]+t*r[0], a[1]+t*r[1]))]
    return []


def line_self_intersections(geom):
    """Geef (type, QgsPointXY) terug, zonder gewone lijnsluitingen."""
    from qgis.core import QgsPointXY
    if QgsWkbTypes.isCurvedType(geom.wkbType()):
        return []
    abstract = geom.constGet()
    parts = ([list(abstract.geometryN(i).vertices()) for i in range(abstract.numGeometries())]
             if geom.isMultipart() else [list(abstract.vertices())])
    segments = []
    for part_id, part in enumerate(parts):
        for i in range(len(part)-1):
            a = (part[i].x(), part[i].y()); b = (part[i+1].x(), part[i+1].y())
            if a != b:
                segments.append((part_id, i, len(part)-1, a, b))
    seen = set()
    for i, (part_a, idx_a, n_a, a, b) in enumerate(segments):
        for part_b, idx_b, n_b, c, d in segments[i+1:]:
            if part_a == part_b and (abs(idx_a-idx_b) == 1 or
                {idx_a, idx_b} == {0, n_a-1}):
                continue
            for kind, xy in _segment_relation(a, b, c, d):
                key = (kind, round(xy[0], 9), round(xy[1], 9))
                if key not in seen:
                    seen.add(key)
                    yield kind, QgsPointXY(*xy)
