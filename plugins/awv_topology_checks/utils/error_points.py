"""Verzamel foutlocaties en toon ze in een tijdelijke QGIS-puntenlaag.

De punten worden naar het project-CRS getransformeerd. Een fout zonder
betrouwbare locatie blijft uitsluitend in het logpaneel zichtbaar.
"""
from qgis.core import (QgsProject, QgsVectorLayer, QgsFeature, QgsField,
                       QgsGeometry, QgsPointXY, QgsCoordinateTransform)
from qgis.PyQt.QtCore import QVariant

_active = None


class ErrorCollector:
    def __init__(self, source):
        self.source = source
        self.items = []

    def add(self, feature, kind, message, point):
        if point is None:
            return
        self.items.append((feature.id(), str(feature['assetId.identificator'])
                           if 'assetId.identificator' in feature.fields().names() else '',
                           kind, message, QgsPointXY(point.x(), point.y())))

    def publish(self):
        if not self.items:
            return None
        project = QgsProject.instance()
        target = project.crs() if project.crs().isValid() else self.source.crs()
        if not target.isValid():
            return None
        layer = QgsVectorLayer(f'Point?crs={target.authid()}',
                               f'AWV_Foutlocaties_{self.source.name()}', 'memory')
        if not layer.isValid():
            return None
        provider = layer.dataProvider()
        provider.addAttributes([QgsField('feature_id', QVariant.LongLong),
                                QgsField('asset_id', QVariant.String),
                                QgsField('fouttype', QVariant.String),
                                QgsField('omschrijving', QVariant.String),
                                QgsField('x', QVariant.Double), QgsField('y', QVariant.Double)])
        layer.updateFields()
        transform = QgsCoordinateTransform(self.source.crs(), target, project)
        features = []
        for fid, asset, kind, message, xy in self.items:
            try:
                location = transform.transform(xy)
                record = QgsFeature(layer.fields())
                record.setGeometry(QgsGeometry.fromPointXY(location))
                record.setAttributes([fid, asset, kind, message[:1000], location.x(), location.y()])
                features.append(record)
            except Exception:
                continue
        if not features:
            return None
        ok, _ = provider.addFeatures(features)
        if not ok:
            return None
        layer.updateExtents()
        project.addMapLayer(layer)
        return layer


def set_collector(collector):
    global _active
    _active = collector


def report(feature, kind, message, point):
    if _active is not None:
        _active.add(feature, kind, message, point)
