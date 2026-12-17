"""Verwijder uitsluitend opeenvolgende identieke XYZ-vertices op een kopie.

De ringsluiting wordt nooit verwijderd. Een wijziging wordt geweigerd
wanneer de geometrie ongeldig wordt of de dimensie/type verandert.
"""
from qgis.core import QgsGeometry, QgsWkbTypes
from ..checks.common_checks import xyz
from ..utils.topology_logger import log, identity, coords


def fix_feature(feature, polygon=False):
    original = feature.geometry()
    if original.isNull() or original.isEmpty() or QgsWkbTypes.isCurvedType(original.wkbType()):
        return original, 0
    candidate = QgsGeometry(original)
    has_z = QgsWkbTypes.hasZ(candidate.wkbType())
    # Alleen aangrenzende vertices. Omgekeerde volgorde behoudt indexen.
    vertices = list(candidate.vertices())
    positions = []
    for i in range(1, len(vertices)):
        if xyz(vertices[i], has_z) == xyz(vertices[i-1], has_z):
            # Polygonen: nooit de laatste ringsluitingsvertex verwijderen.
            # Zonder betrouwbare ringgrenzen corrigeren we polygonen alleen
            # als de QGIS-geometry validatie de wijziging bevestigt.
            if polygon:
                continue
            positions.append((i, vertices[i]))
    removed = 0
    for index, point in reversed(positions):
        test = QgsGeometry(candidate)
        if not test.deleteVertex(index):
            continue
        if test.isEmpty() or test.wkbType() != original.wkbType():
            continue
        if not test.isGeosValid():
            continue
        candidate = test
        removed += 1
        log(f'CORRECTIE: {identity(feature)}, vertex {index + 1} verwijderd; {coords(point)}')
    return candidate, removed
