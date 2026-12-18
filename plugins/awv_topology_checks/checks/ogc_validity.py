"""OGC/GEOS-validatie voor QGIS 4.x, geïnspireerd door JTS IsValidOp.

GEOS is de validatie-engine van QGIS, niet de Java JTS-implementatie.
Foutcodes en teksten zijn daarom niet één-op-één JTS TopologyValidationError.
"""
import math
from qgis.core import QgsGeometryValidator, Qgis, QgsWkbTypes
from ..utils.topology_logger import log, identity, coords
from ..utils.error_points import report


def _geos_errors(geom):
    """Vraag locatiegebonden GEOS-validatiefouten op via PyQGIS."""
    return QgsGeometryValidator.validateGeometry(
        geom, Qgis.GeometryValidationEngine.Geos
    )


def validate_feature(feature, kind, options):
    """Controleer finite XYZ, minimum distinctness en OGC-geometriegeldigheid.

    OGC staat zelfsnijdende LineStrings en dubbele MultiPoints toe.
    Eventuele strengere AWV-regels staan in de aparte controlemodules.
    """
    geom = feature.geometry()
    ident = identity(feature)
    count = 0
    if geom.isNull() or geom.isEmpty():
        # Lege punten zijn OGC-geldig, maar voor AWV-assetdata wordt dit
        # afzonderlijk als datakwaliteitsmelding gelogd.
        log(f'LEEG ASSET: {ident}; geen geometrie (OGC kan lege punten toestaan)', True)
        return 1

    for number, vertex in enumerate(geom.vertices(), 1):
        values = (vertex.x(), vertex.y())
        if QgsWkbTypes.hasZ(geom.wkbType()):
            values += (vertex.z(),)
        if not all(math.isfinite(float(v)) for v in values):
            log(f'ONGELDIGE COÖRDINAAT: {ident}, vertex {number}: {values}', True)
            count += 1

    if kind == 'lines':
        # Dit geldt per LineString-onderdeel; niet voor MultiPoint.
        try:
            parts = geom.asMultiPolyline() if geom.isMultipart() else [geom.asPolyline()]
            for index, part in enumerate(parts, 1):
                if len({(v.x(), v.y()) for v in part}) < 2:
                    log(f'TE WEINIG PUNTEN: {ident}, lijnonderdeel {index}', True)
                    count += 1
        except Exception as exc:
            log(f'LIJNSTRUCTUUR: {ident}, controle niet mogelijk: {exc}', True)
            count += 1

    # GEOS controleert polygonringen, holes, nesting, disconnected interiors
    # en MultiPolygon-interieurs. Geen eigen fragiele heuristieken hiervoor.
    if options.get('ogc_validity', True):
        try:
            for error in _geos_errors(geom):
                where = error.where() if error.hasWhere() else None
                location = coords(where) if where is not None else 'locatie niet beschikbaar'
                log(f'OGC/GEOS ONGELDIG: {ident}, {error.what()}; {location} (laag-CRS)', True)
                report(feature, 'OGC/GEOS', error.what(), where)
                count += 1
        except Exception as exc:
            log(f'OGC/GEOS CONTROLE MISLUKT: {ident}: {exc}', True)
            count += 1
    return count
