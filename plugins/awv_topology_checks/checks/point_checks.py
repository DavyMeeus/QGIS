"""Puntregel: geen identieke XYZ bij gelijke typeURI."""
from qgis.core import QgsWkbTypes
from .common_checks import xyz
from ..utils.topology_logger import identity, coords, log


def check_points(layer):
    if 'typeURI' not in layer.fields().names():
        log('Puntencontrole overgeslagen: veld typeURI ontbreekt.', True)
        return 1
    seen = {}
    errors = 0
    for feature in layer.getFeatures():
        geom = feature.geometry()
        if geom.isNull() or geom.isEmpty():
            log(f'{identity(feature)}: lege geometrie', True)
            errors += 1
            continue
        if QgsWkbTypes.flatType(geom.wkbType()) != QgsWkbTypes.Point or geom.isMultipart():
            log(f'{identity(feature)}: alleen enkelvoudige punten ondersteund', True)
            errors += 1
            continue
        point = geom.constGet()
        key = (str(feature['typeURI']), xyz(point, QgsWkbTypes.hasZ(geom.wkbType())))
        if key in seen:
            log(f'DUBBEL PUNT: {identity(feature)} en feature={seen[key]}, typeURI={key[0]}, {coords(point)}', True)
            errors += 1
        else:
            seen[key] = feature.id()
    return errors
