"""Detecteer vrije lijnuiteinden (dangles) binnen de actieve lijnlaag.

Een eindpunt is verbonden als het exact op een andere lijn ligt, ook
wanneer die aansluiting midden op een lijnsegment ligt. Vergelijking is XY;
Z wordt uitsluitend gelogd. Geen geometrieën worden gewijzigd.
"""
from qgis.core import QgsGeometry, QgsPointXY
from ..utils.topology_logger import log, identity, coords
from ..utils.error_points import report


def _parts(geometry):
    """Geef per lijnonderdeel de begin- en eindvertex terug."""
    if geometry.isMultipart():
        return geometry.asMultiPolyline()
    return [geometry.asPolyline()]


def check_dangles(features, allowed_xy=None):
    """Tel en log vrije eindpunten; exacte XY-verbindingen, zonder tolerantie."""
    valid = [(feature, feature.geometry()) for feature in features
             if not feature.geometry().isNull() and not feature.geometry().isEmpty()]
    allowed_xy = allowed_xy or set()
    count = 0
    excluded = 0
    for feature, geometry in valid:
        try:
            parts = _parts(geometry)
        except Exception as exc:
            log(f'DANGLECONTROLE OVERGESLAGEN: {identity(feature)}: {exc}', True)
            count += 1
            continue
        for part_number, part in enumerate(parts, 1):
            if len(part) < 2:
                continue
            # Gesloten lijnen hebben geen vrije eindpunten.
            if part[0].x() == part[-1].x() and part[0].y() == part[-1].y():
                continue
            for label, point in (('beginpunt', part[0]), ('eindpunt', part[-1])):
                xy = QgsGeometry.fromPointXY(QgsPointXY(point.x(), point.y()))
                connected = False
                for other, other_geom in valid:
                    if other.id() == feature.id():
                        continue
                    if other_geom.distance(xy) == 0:
                        connected = True
                        break
                if not connected and (point.x(), point.y()) in allowed_xy:
                    excluded += 1
                    log(f'TOEGESTANE DANGLE UITGESLOTEN: {identity(feature)}, '
                        f'onderdeel {part_number}, {label}; {coords(point)} (laag-CRS)')
                    continue
                if not connected:
                    log(f'DANGLE: {identity(feature)}, onderdeel {part_number}, '
                        f'{label}; {coords(point)} (laag-CRS, XY)', True)
                    report(feature, 'dangle', f'{label}, onderdeel {part_number}', point)
                    count += 1
    log(f'DANGLE SAMENVATTING: {count} gemeld, {excluded} toegestane uitgesloten')
    return count
