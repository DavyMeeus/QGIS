"""Corrigeer uitsluitend aangrenzende identieke XYZ-vertices op een kopie.

Polygonen: ringsluiting blijft behouden. Elke kandidaat wordt pas aanvaard
als de geometrie geldig blijft, het type behouden blijft en de oppervlakte
niet verandert (relatieve tolerantie 1e-10).
"""
from qgis.core import QgsGeometry, QgsWkbTypes
from awv_common.gis.geometry_checks import xyz
from ..utils.topology_logger import log, identity, coords


def _ring_indices(geom):
    """Globale vertexindexen die een polygonring afsluiten."""
    abstract = geom.constGet()
    polygons = ([abstract.geometryN(i) for i in range(abstract.numGeometries())]
                if geom.isMultipart() else [abstract])
    endings = set()
    offset = 0
    for poly in polygons:
        rings = [poly.exteriorRing()] + [poly.interiorRing(i) for i in range(poly.numInteriorRings())]
        for ring in rings:
            count = len(list(ring.vertices()))
            if count:
                endings.add(offset + count - 1)
            offset += count
    return endings


def fix_feature(feature, polygon=False):
    original = feature.geometry()
    if original.isNull() or original.isEmpty() or QgsWkbTypes.isCurvedType(original.wkbType()):
        return original, 0
    if not original.isGeosValid():
        log(f'CORRECTIE OVERGESLAGEN: {identity(feature)}, geometrie vooraf ongeldig', True)
        return original, 0
    candidate = QgsGeometry(original)
    has_z = QgsWkbTypes.hasZ(candidate.wkbType())
    vertices = list(candidate.vertices())
    ring_ends = _ring_indices(candidate) if polygon else set()
    indices = [(i, vertices[i]) for i in range(1, len(vertices))
               if i not in ring_ends and i-1 not in ring_ends
               and xyz(vertices[i], has_z) == xyz(vertices[i-1], has_z)]
    accepted = []
    for index, point in reversed(indices):
        test = QgsGeometry(candidate)
        if not test.deleteVertex(index) or test.isEmpty() or test.wkbType() != original.wkbType():
            continue
        if not test.isGeosValid():
            continue
        if polygon and abs(test.area()-original.area()) > max(1e-10, abs(original.area())*1e-10):
            continue
        candidate = test
        accepted.append((index, point))
    for index, point in accepted:
        log(f'CORRECTIE: {identity(feature)}, aangrenzende vertex {index+1} verwijderd; {coords(point)}')
    return candidate, len(accepted)
