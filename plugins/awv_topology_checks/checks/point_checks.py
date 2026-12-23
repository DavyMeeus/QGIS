"""Puntregel: geen identieke XYZ bij gelijke typeURI."""
from qgis.core import QgsWkbTypes
from awv_common.gis.geometry_checks import xyz
from .ogc_validity import validate_feature
from ..utils.topology_logger import identity, coords, log


def check_points(layer, options=None):
    options = options or {}
    compare = options.get('duplicate_xyz_same_type', True)
    if compare and 'typeURI' not in layer.fields().names():
        log('Dubbele-puntencontrole overgeslagen: typeURI ontbreekt.', True)
        compare = False
    seen = {}
    errors = 0
    for feature in layer.getFeatures():
        geom = feature.geometry()
        errors += validate_feature(feature, 'points', options)
        if geom.isNull() or geom.isEmpty():
            continue
        if QgsWkbTypes.flatType(geom.wkbType()) != QgsWkbTypes.Point or geom.isMultipart():
            log(f'{identity(feature)}: alleen enkelvoudige punten ondersteund', True)
            errors += 1
            continue
        if not compare:
            continue
        point = geom.constGet()
        key = (str(feature['typeURI']), xyz(point, QgsWkbTypes.hasZ(geom.wkbType())))
        if key in seen:
            log(f'DUBBEL PUNT: {identity(feature)} en feature={seen[key]}, typeURI={key[0]}, {coords(point)}', True)
            errors += 1
        else:
            seen[key] = feature.id()
    return errors
