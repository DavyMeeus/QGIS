"""AWV Topologiecontrole 0.3.0: regels automatisch per geometriesoort.

Alle controles standaard aan. Alleen controleren wijzigt niets.
Controleren en corrigeren maakt een tijdelijke geheugenlaag met correcties.
"""
import json
from pathlib import Path
from qgis.PyQt.QtGui import QAction, QIcon
from qgis.PyQt.QtWidgets import (QDialog, QVBoxLayout, QLabel, QCheckBox,
    QPushButton, QHBoxLayout, QMessageBox, QComboBox)
from qgis.core import (QgsWkbTypes, QgsMapLayerType, QgsVectorLayer,
    QgsProject, QgsFeature, QgsGeometry, QgsCoordinateTransform, QgsPointXY)
from .checks.point_checks import check_points
from .checks.line_checks import check_lines
from .checks.polygon_checks import check_polygons
from .fixes.duplicate_vertices import fix_feature
from .utils.topology_logger import log, identity
from .utils.error_points import ErrorCollector, set_collector

DEFAULT_RULES = Path(__file__).parent / 'config' / 'rules.json'


class AWVTopologyChecks:
    """QGIS-controller: kiest automatisch de juiste controlemodules."""
    def __init__(self, iface):
        self.iface = iface
        self.action = None

    def initGui(self):
        icon = Path(__file__).parent / 'icon.svg'
        if not icon.exists():
            icon = Path(__file__).parent / 'icon.png'
        self.action = QAction(QIcon(str(icon)) if icon.exists() else QIcon(),
                              'AWV Topologie controleren', self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToVectorMenu('AWV Topologie', self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        if self.action:
            self.iface.removePluginVectorMenu('AWV Topologie', self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action = None

    def run(self):
        layer = self.iface.activeLayer()
        if layer is None or layer.type() != QgsMapLayerType.VectorLayer:
            QMessageBox.warning(self.iface.mainWindow(), 'AWV Topologie', 'Selecteer een vectorlaag.')
            return
        types = {QgsWkbTypes.PointGeometry: 'points',
                 QgsWkbTypes.LineGeometry: 'lines',
                 QgsWkbTypes.PolygonGeometry: 'polygons'}
        kind = types.get(layer.geometryType())
        if kind is None:
            QMessageBox.warning(self.iface.mainWindow(), 'AWV Topologie', 'Geometrietype wordt niet ondersteund.')
            return
        rules = json.loads(DEFAULT_RULES.read_text(encoding='utf-8'))[kind]
        dialog = QDialog(self.iface.mainWindow())
        dialog.setWindowTitle('AWV Topologiecontrole')
        dialog.resize(480, 300)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(f'Laag: {layer.name()} | geometrie: {kind}'))
        boxes = {}
        descriptions = {
            'duplicate_xyz_same_type': 'Dubbele XYZ-punten met gelijke typeURI',
            'duplicate_vertices': 'Dubbele XYZ-vertices',
            'fix_consecutive_duplicates': 'Opeenvolgende dubbele vertices verwijderen',
            'self_intersections': 'Self-intersections en geometriefouten',
            'overlap_same_type': 'Overlappende lijnen met gelijke typeURI',
            'dangles': 'Vrije lijnuiteinden (dangles) met XY-coordinaten',
            'exclude_allowed_dangles': 'Toegestane dangles uitsluiten via puntenlaag',
            'geometry_validity': 'Geometriegeldigheid',
            'ogc_validity': 'OGC/GEOS geldigheid (JTS-achtige regels)',
            'overlap_rules': 'Overlappende polygonen (regels per typeURI)',
        }
        for key, enabled in rules.items():
            box = QCheckBox(descriptions.get(key, key))
            box.setChecked(bool(enabled))
            boxes[key] = box
            layout.addWidget(box)
        allowed_combo = None
        if kind == 'lines':
            layout.addWidget(QLabel('Puntenlaag met toegestane vrije lijnuiteinden:'))
            allowed_combo = QComboBox(dialog)
            allowed_combo.addItem('Geen uitzonderingslaag geselecteerd', None)
            for candidate in sorted(QgsProject.instance().mapLayers().values(), key=lambda item: item.name()):
                if (candidate.type() == QgsMapLayerType.VectorLayer
                        and candidate.geometryType() == QgsWkbTypes.PointGeometry):
                    allowed_combo.addItem(candidate.name(), candidate.id())
            layout.addWidget(allowed_combo)
            allowed_combo.setEnabled(boxes['exclude_allowed_dangles'].isChecked())
            boxes['exclude_allowed_dangles'].toggled.connect(allowed_combo.setEnabled)
        layout.addWidget(QLabel('Correcties worden uitsluitend op een nieuwe tijdelijke laag uitgevoerd.'))
        row = QHBoxLayout()
        inspect = QPushButton('Alleen controleren')
        repair = QPushButton('Controleren en corrigeren')
        row.addWidget(inspect)
        row.addWidget(repair)
        layout.addLayout(row)

        def execute(correct):
            options = {key: box.isChecked() for key, box in boxes.items()}
            if (kind == 'lines' and options.get('dangles')
                    and options.get('exclude_allowed_dangles') and allowed_combo.currentData()):
                point_layer = QgsProject.instance().mapLayer(allowed_combo.currentData())
                if point_layer is None or not point_layer.isValid() or not point_layer.crs().isValid() or not layer.crs().isValid():
                    QMessageBox.warning(dialog, 'Ongeldige laag', 'Controleer de uitzonderingslaag en haar CRS.')
                    return
                try:
                    transform = QgsCoordinateTransform(point_layer.crs(), layer.crs(), QgsProject.instance())
                    allowed = set()
                    for point_feature in point_layer.getFeatures():
                        geometry = point_feature.geometry()
                        if geometry.isNull() or geometry.isEmpty():
                            continue
                        points = geometry.asMultiPoint() if geometry.isMultipart() else [geometry.asPoint()]
                        for point in points:
                            transformed = transform.transform(QgsPointXY(point.x(), point.y()))
                            allowed.add((transformed.x(), transformed.y()))
                    options['allowed_dangle_xy'] = allowed
                    log(f'UITZONDERINGEN: {len(allowed)} XY-locaties uit {point_layer.name()} geladen')
                except Exception as exc:
                    QMessageBox.warning(dialog, 'Uitzonderingen mislukt', str(exc))
                    return
            elif kind == 'lines' and options.get('exclude_allowed_dangles') and options.get('dangles'):
                log('UITZONDERINGEN: geen puntenlaag geselecteerd; alle vrije uiteinden worden gemeld.')
            dialog.accept()
            self.execute(layer, kind, options, correct)

        inspect.clicked.connect(lambda: execute(False))
        repair.clicked.connect(lambda: execute(True))
        dialog.exec()

    def execute(self, layer, kind, options, correct):
        """Controleer eerst de bronlaag, corrigeer alleen op een kopie."""
        collector = ErrorCollector(layer)
        set_collector(collector)
        log(f'START: {layer.name()} ({kind}), {layer.featureCount()} objecten, corrigeren={correct}')
        if kind == 'points':
            errors = check_points(layer, options)
        elif kind == 'lines':
            errors = check_lines(layer, options)
        else:
            errors = check_polygons(layer, options)
        removed = 0
        output_name = '-'
        if correct and kind in ('lines', 'polygons') and options.get('fix_consecutive_duplicates'):
            # Een memorylaag behoudt bronlaag en attributen; nog niet opslaan.
            crs = layer.crs().authid()
            geom_name = QgsWkbTypes.displayString(layer.wkbType())
            copy = QgsVectorLayer(f'{geom_name}?crs={crs}', layer.name() + '_AWV_gecorrigeerd', 'memory')
            if not copy.isValid():
                log('CORRECTIE AFGEBROKEN: tijdelijke laag kon niet worden gemaakt.', True)
                return
            provider = copy.dataProvider()
            provider.addAttributes(list(layer.fields()))
            copy.updateFields()
            result_features = []
            for feature in layer.getFeatures():
                new = QgsFeature(copy.fields())
                new.setAttributes(feature.attributes())
                geometry, count = fix_feature(feature, polygon=(kind == 'polygons'))
                new.setGeometry(geometry)
                result_features.append(new)
                removed += count
            success, added = provider.addFeatures(result_features)
            if not success or len(added) != len(result_features):
                log('CORRECTIE AFGEBROKEN: objecten konden niet allemaal gekopieerd worden.', True)
                return
            copy.updateExtents()
            QgsProject.instance().addMapLayer(copy)
            output_name = copy.name()
        points = collector.publish()
        set_collector(None)
        point_name = points.name() if points else '-'
        log(f'EINDE: {errors} melding(en), {removed} vertexverwijdering(en), uitvoerlaag={output_name}, foutpunten={point_name}')
        QMessageBox.information(self.iface.mainWindow(), 'AWV Topologiecontrole',
            f'{errors} melding(en)\n{removed} vertices verwijderd\nUitvoerlaag: {output_name}\nFoutpunten: {point_name}\nZie Logberichten > AWV Topologie.')
