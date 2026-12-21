import os
from qgis.PyQt.QtGui import QAction, QIcon
from qgis.PyQt.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                                 QLineEdit, QPushButton, QFileDialog, QDialogButtonBox,
                                 QMessageBox, QProgressBar)
from qgis.core import QgsProject, QgsVectorLayer, QgsCoordinateReferenceSystem
from qgis.gui import QgsProjectionSelectionWidget
from .converter import detect_crs
from .converter import convert


class ExportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('GeoJSON naar GeoPackage per typeURI')
        self.resize(650, 190)
        layout = QVBoxLayout(self)
        self.input = QLineEdit()
        self.output = QLineEdit()
        for title, edit, callback in [
            ('Invoer GeoJSON', self.input, self.browse_input),
            ('Uitvoer GeoPackage', self.output, self.browse_output),
        ]:
            layout.addWidget(QLabel(title))
            row = QHBoxLayout()
            row.addWidget(edit)
            button = QPushButton('Bladeren...')
            button.clicked.connect(callback)
            row.addWidget(button)
            layout.addLayout(row)
        layout.addWidget(QLabel('Doelprojectiesysteem (standaard: projectie uit GeoJSON)'))
        self.crs_widget = QgsProjectionSelectionWidget()
        layout.addWidget(self.crs_widget)
        self.input.editingFinished.connect(self.update_source_crs)
        self.progress = QProgressBar()
        self.progress.setValue(0)
        layout.addWidget(self.progress)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Exporteren')
        self.buttons.accepted.connect(self.export)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

    def browse_input(self):
        path, _ = QFileDialog.getOpenFileName(self, 'GeoJSON kiezen', '', 'GeoJSON (*.geojson *.json)')
        if path:
            self.input.setText(path)
            self.update_source_crs()
            if not self.output.text():
                self.output.setText(os.path.splitext(path)[0] + '.gpkg')

    def update_source_crs(self):
        path = self.input.text().strip()
        if not os.path.isfile(path):
            return
        try:
            authid = detect_crs(path)
            crs = QgsCoordinateReferenceSystem(authid)
            if not crs.isValid():
                QMessageBox.warning(self, 'Projectie onbekend',
                                    'Bronprojectie niet herkend: ' + authid)
                return
            self.crs_widget.setCrs(crs)
        except Exception as error:
            QMessageBox.warning(self, 'Projectie niet gelezen', str(error))

    def browse_output(self):
        path, _ = QFileDialog.getSaveFileName(self, 'GeoPackage kiezen', self.output.text(), 'GeoPackage (*.gpkg)')
        if path:
            self.output.setText(path if path.lower().endswith('.gpkg') else path + '.gpkg')

    def export(self):
        src, dst = self.input.text().strip(), self.output.text().strip()
        if not src or not dst:
            QMessageBox.warning(self, 'Ontbrekende parameters', 'Kies een invoerbestand en een uitvoerbestand.')
            return
        if os.path.exists(dst):
            answer = QMessageBox.question(self, 'Overschrijven?',
                'Het GeoPackage bestaat al. Alle bestaande lagen in dit bestand vervangen?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.buttons.setEnabled(False)
        try:
            def progress(done, total):
                self.progress.setValue(int(done * 100 / total))
            crs = self.crs_widget.crs()
            if not crs.isValid():
                raise ValueError('Selecteer een geldig doelprojectiesysteem')
            result = convert(src, dst, progress, target_crs=crs.authid() or crs.toWkt())
            loaded = 0
            for name, count in result:
                layer = QgsVectorLayer(dst + '|layername=' + name, name, 'ogr')
                if layer.isValid():
                    QgsProject.instance().addMapLayer(layer)
                    loaded += 1
            QMessageBox.information(self, 'Export voltooid',
                '%d objecten in %d lagen opgeslagen.\n%d lagen toegevoegd aan QGIS.\n\n%s' %
                (sum(c for _, c in result), len(result), loaded, dst))
            self.accept()
        except Exception as error:
            QMessageBox.critical(self, 'Export mislukt', str(error))
        finally:
            self.buttons.setEnabled(True)


class TypeUriPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None

    def initGui(self):
        icon_path = os.path.join(
            os.path.dirname(__file__),
            "icon.svg"
        )

        self.action = QAction(
            QIcon(icon_path),
            "GeoJSON naar GeoPackage per typeURI",
            self.iface.mainWindow()
        )

        self.action.triggered.connect(self.run)

        self.iface.addPluginToMenu(
            "TypeURI naar GeoPackage",
            self.action
        )

        self.iface.addToolBarIcon(self.action)

    def unload(self):
        self.iface.removePluginMenu('TypeURI naar GeoPackage', self.action)
        self.iface.removeToolBarIcon(self.action)

    def run(self):
        dialog = ExportDialog(self.iface.mainWindow())
        dialog.exec()
