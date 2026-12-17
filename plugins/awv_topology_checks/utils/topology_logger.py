"""Logmeldingen in het QGIS-paneel Logberichten > AWV Topologie."""
from qgis.core import QgsMessageLog, Qgis

TAG = 'AWV Topologie'


def log(message, warning=False):
    QgsMessageLog.logMessage(str(message), TAG, Qgis.Warning if warning else Qgis.Info)


def identity(feature):
    """Geef feature-ID en, indien aanwezig, de assetidentificator."""
    names = feature.fields().names()
    asset = feature['assetId.identificator'] if 'assetId.identificator' in names else '-'
    return f'feature={feature.id()}, assetId.identificator={asset}'


def coords(point):
    """Rapporteer XY en Z wanneer de geometrie die bevat."""
    try:
        z = point.z()
        return f'X={point.x():.8f}, Y={point.y():.8f}, Z={z:.8f}'
    except (AttributeError, TypeError, ValueError):
        return f'X={point.x():.8f}, Y={point.y():.8f}'
