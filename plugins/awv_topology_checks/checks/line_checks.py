"""Lijncontroles: vertices, self-intersections en overlapping per typeURI."""
from qgis.core import QgsGeometry
from .dangle_checks import check_dangles
from .ogc_validity import validate_feature
from awv_common.gis.geometry_checks import duplicate_vertices
from awv_common.gis.line_intersections import line_self_intersections
from ..utils.error_points import report
from ..utils.topology_logger import log, identity, coords


def check_lines(layer, options):
    errors = 0
    features = list(layer.getFeatures())
    for feature in features:
        geom = feature.geometry()
        if geom.isNull() or geom.isEmpty():
            errors += validate_feature(feature, 'lines', options)
            continue
        if options.get('duplicate_vertices'):
            for index, previous, point in duplicate_vertices(geom):
                log(f'DUBBELE VERTEX: {identity(feature)}, vertex {index + 1} = {previous + 1}; {coords(point)}', True)
                report(feature, 'dubbele_vertex', 'Herhaalde XYZ-vertex', point)
                errors += 1
        errors += validate_feature(feature, 'lines', options)
        if options.get('self_intersections'):
            try:
                findings = list(line_self_intersections(geom))
                for kind, point in findings:
                    message = f'{kind}: {coords(point)} (laag-CRS)'
                    log(f'AWV LIJNFOUT: {identity(feature)}, {message}', True)
                    report(feature, kind, message, point)
                    errors += 1
                if not findings and not geom.isSimple():
                    log(f'AWV LIJNFOUT: {identity(feature)} niet simpel; exacte locatie niet bepaald', True)
                    errors += 1
            except Exception as exc:
                log(f'AWV LIJNCONTROLE MISLUKT: {identity(feature)}: {exc}', True)
                errors += 1
    if options.get('dangles'):
        errors += check_dangles(features, options.get('allowed_dangle_xy'))
    if options.get('overlap_same_type'):
        if 'typeURI' not in layer.fields().names():
            log('Lijnoverlapcontrole overgeslagen: typeURI ontbreekt.', True)
            return errors + 1
        # Elke combinatie eenmaal. Een puntkruising is geen lijnoverlap.
        for i, first in enumerate(features):
            for second in features[i + 1:]:
                if first['typeURI'] != second['typeURI']:
                    continue
                a, b = first.geometry(), second.geometry()
                if a.isEmpty() or b.isEmpty() or not a.boundingBox().intersects(b.boundingBox()):
                    continue
                try:
                    common = a.intersection(b)
                    if not common.isEmpty() and common.length() > 0:
                        log(f'LIJNOVERLAP: feature {first.id()} en {second.id()}, typeURI={first["typeURI"]}, overlaplengte={common.length():.3f} laageenheden', True)
                        errors += 1
                except Exception as exc:
                    log(f'Overlapcontrole mislukt voor {first.id()}/{second.id()}: {exc}', True)
                    errors += 1
    return errors
