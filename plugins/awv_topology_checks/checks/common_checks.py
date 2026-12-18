"""Gedeelde geometriehulpfuncties en self-intersection rapportage."""
from qgis.core import QgsGeometry
from ..utils.topology_logger import coords


def xyz(point, has_z):
    """Exacte XYZ-sleutel; 2D blijft afzonderlijk van 3D."""
    return (point.x(), point.y(), point.z() if has_z else None)


def self_intersections(geometry):
    """Meld geometrievalidatiefouten en hun XY-locatie, zonder herstel.

    GEOS rapporteert niet bij iedere fout een punt. Dat wordt expliciet gemeld.
    """
    problems = []
    for error in geometry.validateGeometry():
        text = error.what()
        try:
            location = error.where() if error.hasWhere() else None
        except (AttributeError, RuntimeError):
            location = None
        position = coords(location) if location is not None else 'locatie onbekend'
        problems.append(f'{text}; {position}')
    return problems

# ============================================================
# LIJNVERTICES OPHALEN MET BEHOUD VAN XYZ
# ============================================================

def _line_parts(geometry):
    """
    Haalt de vertices van een lijngeometrie op.

    Ondersteunt:
    - LineString
    - LineStringZ
    - MultiLineString
    - MultiLineStringZ

    Belangrijk:
    We gebruiken vertices() in plaats van asPolyline(),
    omdat asPolyline() de Z-coördinaten niet behoudt.
    """

    abstract = geometry.constGet()

    if geometry.isMultipart():
        return [
            list(abstract.geometryN(i).vertices())
            for i in range(abstract.numGeometries())
        ]

    return [list(abstract.vertices())]


def duplicate_vertices(geometry, polygon=False):
    """Meld dubbele XYZ-vertices, behalve een geldige lijnsluiting.

    Een lijnsluiting is toegestaan wanneer begin en einde exact dezelfde
    XYZ hebben en er minstens drie tussenliggende vertices aanwezig zijn.
    Bij multipart-lijnen geldt dit per afzonderlijk onderdeel.
    Andere herhalingen blijven meldingen opleveren.
    """
    from qgis.core import QgsWkbTypes
    has_z = QgsWkbTypes.hasZ(geometry.wkbType())
    if polygon:
        return []  # Bestaand gedrag voor polygonen behouden.

    if (QgsWkbTypes.geometryType(geometry.wkbType()) == QgsWkbTypes.LineGeometry
            and not QgsWkbTypes.isCurvedType(geometry.wkbType())):
        parts = _line_parts(geometry)
    else:
        parts = [list(geometry.vertices())]

    problems = []
    offset = 0
    for part in parts:
        seen = {}
        closure_allowed = (len(part) >= 5 and xyz(part[0], has_z) == xyz(part[-1], has_z))
        for index, point in enumerate(part):
            key = xyz(point, has_z)
            if key in seen:
                if closure_allowed and index == len(part) - 1 and seen[key] == 0:
                    continue
                problems.append((offset + index, offset + seen[key], point))
            else:
                seen[key] = index
        offset += len(part)
    return problems
