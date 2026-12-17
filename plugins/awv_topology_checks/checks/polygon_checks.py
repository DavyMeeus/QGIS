"""Polygooncontroles, zonder automatische herstel van self-intersections."""
from .common_checks import self_intersections, xyz
from qgis.core import QgsWkbTypes
from ..utils.topology_logger import coords
from ..utils.topology_logger import log, identity


def check_polygons(layer, options):
    errors = 0
    for feature in layer.getFeatures():
        geom = feature.geometry()
        if geom.isNull() or geom.isEmpty():
            log(f'{identity(feature)}: lege geometrie', True)
            errors += 1
            continue
        if options.get('duplicate_vertices') and not QgsWkbTypes.isCurvedType(geom.wkbType()):
            has_z = QgsWkbTypes.hasZ(geom.wkbType())
            # Per ring vergelijken zodat normale ringsluitingen toegestaan zijn.
            primitive = geom.constGet()
            polygons = [primitive] if not geom.isMultipart() else [primitive.geometryN(i) for i in range(primitive.numGeometries())]
            for polygon in polygons:
                rings = [polygon.exteriorRing()] + [polygon.interiorRing(i) for i in range(polygon.numInteriorRings())]
                for ring_index, ring in enumerate(rings, 1):
                    vertices = list(ring.vertices())
                    seen = {}
                    for index, point in enumerate(vertices):
                        key = xyz(point, has_z)
                        if index == len(vertices) - 1 and key == xyz(vertices[0], has_z):
                            continue  # Geldige ringsluiting.
                        if key in seen:
                            log(f'DUBBELE POLYGOONVERTEX: {identity(feature)}, ring={ring_index}, vertex={index + 1}, vorige={seen[key] + 1}; {coords(point)}', True)
                            errors += 1
                        else:
                            seen[key] = index
        if options.get('self_intersections') or options.get('geometry_validity'):
            for issue in self_intersections(geom):
                log(f'POLYGOONFOUT: {identity(feature)}: {issue}', True)
                errors += 1
    return errors
