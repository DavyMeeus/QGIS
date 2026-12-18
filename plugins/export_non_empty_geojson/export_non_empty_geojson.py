"""GeoJSON-export voor QGIS 4.x.

Enige inhoudelijke controle: assetId.identificator is ingevuld en uniek.
Topologische controles gebeuren in de afzonderlijke AWV Topologiecontrole.
Geometrie wordt technisch omgezet naar XYZ en Lambert-CRS.
Gebogen geometrieën worden met een tolerantie van 0,01 m gesegmenteerd.
"""

import json
import math
import os
import tempfile

from qgis.PyQt.QtCore import QCoreApplication, QDate, QDateTime, QTime, Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
    QAction, QFileDialog, QMessageBox, QInputDialog,
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QListWidget, QListWidgetItem, QPushButton,
    QDialogButtonBox
)
from qgis.core import (
    NULL,
    QgsAbstractGeometry,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsGeometry,
    QgsMapLayerType,
    QgsPointXY,
    QgsProject,
    QgsWkbTypes,
    QgsUnitTypes,
)


class ExportNonEmptyGeoJsonPlugin:
    ASSET_FIELD = "assetId.identificator"
    # Alleen de identificator is een verplichte inhoudelijke exportcontrole.
    REQUIRED_FIELDS = (
        "typeURI",
        "assetId.identificator",
        "assetId.toegekendDoor",
        "isActief",
        "toestand",
        "datumOprichtingObject"
    )
    CURVE_TOLERANCE_METERS = 0.01

    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.plugin_dir = os.path.dirname(__file__)

    def tr(self, text):
        return QCoreApplication.translate("ExportNonEmptyGeoJsonPlugin", text)

    def initGui(self):
        icon = os.path.join(self.plugin_dir, "icon.svg")
        self.action = QAction(QIcon(icon), self.tr("Exporteer naar GeoJSON"), self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToVectorMenu(self.tr("&Export Non Empty GeoJSON"), self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        if self.action:
            self.iface.removePluginVectorMenu(self.tr("&Export Non Empty GeoJSON"), self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action = None

    def run(self):

        # =====================================================
        # 1. Controleer de actieve vectorlaag
        # =====================================================

        layer = self.iface.activeLayer()

        if layer is None or layer.type() != QgsMapLayerType.VectorLayer:
            QMessageBox.warning(
                self.iface.mainWindow(),
                "Geen vectorlaag",
                "Selecteer eerst een vectorlaag."
            )
            return

        # ============================================================
        # CONTROLE OP VERPLICHTE VELDEN
        # ============================================================

        missing_fields = [
            field_name
            for field_name in self.REQUIRED_FIELDS
            if layer.fields().indexFromName(field_name) < 0
        ]

        if missing_fields:
            QMessageBox.critical(
                self.iface.mainWindow(),
                "Ontbrekende verplichte velden",
                "De volgende velden ontbreken:\n\n"
                + "\n".join(missing_fields)
            )

            return

        # =====================================================
        # 1. Selecteer de velden voor export
        # =====================================================

        selected_fields = self.choose_export_fields(layer)

        # Gebruiker heeft geannuleerd
        if selected_fields is None:
            return

        # =====================================================
        # 3. Kies welke features geëxporteerd worden
        # =====================================================

        selected_only = False

        if layer.selectedFeatureCount() > 0:

            choice, ok = QInputDialog.getItem(
                self.iface.mainWindow(),
                "Features kiezen",
                "Welke features exporteren?",
                [
                    f"Alle features ({layer.featureCount()})",
                    (
                        "Enkel geselecteerde features "
                        f"({layer.selectedFeatureCount()})"
                    )
                ],
                0,
                False
            )

            if not ok:
                return

            selected_only = choice.startswith(
                "Enkel geselecteerde"
            )

        # =====================================================
        # 4. Kies het exportprojectiesysteem
        # =====================================================

        choice, ok = QInputDialog.getItem(
            self.iface.mainWindow(),
            "Export-CRS",
            "Kies het export-CRS:",
            [
                "Lambert 08 (EPSG:3812)",
                "Lambert 72 (EPSG:31370)"
            ],
            0,
            False
        )

        if not ok:
            return

        target_crs = QgsCoordinateReferenceSystem(
            "EPSG:3812"
            if "3812" in choice
            else "EPSG:31370"
        )

        source_crs = layer.crs()
        project_crs = QgsProject.instance().crs()

        # =====================================================
        # 5. Controleer de projectiesystemen
        # =====================================================

        if not source_crs.isValid() or not target_crs.isValid():

            QMessageBox.critical(
                self.iface.mainWindow(),
                "CRS-fout",
                (
                    "Het laag-CRS of export-CRS is ongeldig. "
                    "Controleer de laageigenschappen."
                )
            )
            return

        # =====================================================
        # 6. Toon CRS-diagnose
        # =====================================================

        msg = (
            f"Bronlaag: {source_crs.authid()} "
            f"({source_crs.description()})\n"

            f"Projectweergave: "
            f"{project_crs.authid() if project_crs.isValid() else 'onbekend'}\n"

            f"Export: {target_crs.authid()}\n\n"
        )

        if source_crs != target_crs:

            msg += (
                f"Transformatie: "
                f"{source_crs.authid()} -> {target_crs.authid()}"
            )

        else:

            msg += "Geen CRS-transformatie nodig."

        msg += (
            "\n\nHet project-CRS wordt NIET als bron gebruikt."
            "\nGebogen geometrieën worden NA de transformatie "
            "naar Lambert gesegmenteerd."
            "\nMaximale boog-koorde-afwijking: 0,01 m (1 cm)."

        )

        # =====================================================
        # 7. Vraag bevestiging
        # =====================================================

        answer = QMessageBox.question(
            self.iface.mainWindow(),
            "CRS-diagnose en bevestiging",
            msg + "\n\nVerdergaan?",
            (
                QMessageBox.StandardButton.Yes |
                QMessageBox.StandardButton.No
            ),
            QMessageBox.StandardButton.Yes
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        # =====================================================
        # 8. Kies de uitvoerlocatie
        # =====================================================

        output_path, _ = QFileDialog.getSaveFileName(
            self.iface.mainWindow(),
            "GeoJSON opslaan",
            f"{layer.name()}.geojson",
            "GeoJSON (*.geojson)"
        )

        if not output_path:
            return

        if not output_path.lower().endswith(".geojson"):
            output_path += ".geojson"


        # =====================================================
        # 9. Voer de export uit
        # =====================================================

        try:

            count, z_count, curved_count = (
                self.export_layer_to_geojson(
                    layer,
                    output_path,
                    target_crs,
                    selected_only,
                    selected_fields
                )
            )

        except Exception as exc:

            box = QMessageBox(self.iface.mainWindow())

            box.setIcon(
                QMessageBox.Icon.Critical
            )

            box.setWindowTitle(
                "Export mislukt"
            )

            box.setText(
                "Export afgebroken. "
                "Er werd geen nieuw GeoJSON-bestand geschreven."
            )

            box.setInformativeText(
                str(exc)[:800]
            )

            box.setDetailedText(
                str(exc)
            )

            box.exec()
            return

        # =====================================================
        # 10. Toon het exportresultaat
        # =====================================================

        QMessageBox.information(
            self.iface.mainWindow(),
            "Export geslaagd",
            (
                f"Bestand: {output_path}\n"
                f"Features: {count}\n"
                f"Ontbrekende Z-waarden aangevuld: {z_count}\n"
                f"Gebogen geometrieën omgezet: {curved_count}\n"
                f"Export-CRS: {target_crs.authid()}"
            )
        )

    @staticmethod
    def is_empty(value):
        if value is None:
            return True
        try:
            if value == NULL:
                return True
        except (TypeError, ValueError):
            pass
        if isinstance(value, str):
            return not value.strip()
        return False

    @staticmethod
    def convert_value(value):
        if isinstance(value, QDateTime):
            return value.toString("yyyy-MM-ddTHH:mm:ss")
        if isinstance(value, QDate):
            return value.toString("yyyy-MM-dd")
        if isinstance(value, QTime):
            return value.toString("HH:mm:ss")
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, (bool, int, float, list, dict)):
            return value
        return str(value)

    @staticmethod
    def valid_number(value, axis):
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f"{axis}-coördinaat ontbreekt of is geen getal: {value!r}")
        if not math.isfinite(number):
            raise ValueError(f"{axis}-coördinaat is niet eindig: {value!r}")
        return number

    def point_coordinates(self, point, has_z):
        x = self.valid_number(point.x(), "X")
        y = self.valid_number(point.y(), "Y")
        if not has_z:
            return [x, y, 0.0], 1
        try:
            z = float(point.z())
            if math.isfinite(z):
                return [x, y, z], 0
        except (AttributeError, TypeError, ValueError, OverflowError):
            pass
        return [x, y, 0.0], 1

    def normalize_geometry(self, geometry):
        """Zet gebogen geometrie om voor export, zonder topologische toets."""
        if geometry is None or geometry.isNull() or geometry.isEmpty():
            raise ValueError("Geometrie kan niet als GeoJSON worden geschreven: leeg.")
        curved = QgsWkbTypes.isCurvedType(geometry.wkbType())
        if curved:
            geometry = geometry.segmentize(
                self.CURVE_TOLERANCE_METERS,
                QgsAbstractGeometry.MaximumDifference,
            )
        return geometry, curved

    def geometry_json(self, geom, epsg):
        """Serialiseer QGIS-geometrie, inclusief Multi*, zonder topologieregels.

        GeoJSON-coördinaten krijgen een Z-waarde 0 als deze ontbreekt.
        De geometrische structuur wordt door QGIS zelf geëxporteerd.
        """
        geometry = json.loads(geom.asJson())
        filled = 0

        def xyz(value):
            nonlocal filled
            if isinstance(value, list) and value and isinstance(value[0], (int, float)):
                if len(value) < 2:
                    raise ValueError("Coördinaat bevat geen X en Y")
                coords = [self.valid_number(value[0], "X"), self.valid_number(value[1], "Y")]
                if len(value) >= 3 and value[2] is not None:
                    coords.append(self.valid_number(value[2], "Z"))
                else:
                    coords.append(0.0)
                    filled += 1
                return coords
            if isinstance(value, list):
                return [xyz(child) for child in value]
            raise ValueError("Niet ondersteunde GeoJSON-coördinaatstructuur")

        if geometry.get("type") == "GeometryCollection":
            raise ValueError("GeometryCollection kan niet met de vereiste XYZ-uitvoer worden verwerkt")
        geometry["coordinates"] = xyz(geometry["coordinates"])
        geometry["crs"] = {"type": "name", "properties": {"name": epsg}}
        return geometry, filled

    def choose_export_fields(self, layer):
        dialog = QDialog(self.iface.mainWindow())
        dialog.setWindowTitle("Velden selecteren voor GeoJSON")
        dialog.resize(500, 600)

        layout = QVBoxLayout(dialog)

        layout.addWidget(QLabel(
            "Selecteer de velden die je wilt exporteren.\n"
            "Verplichte velden kunnen niet uitgevinkt worden.\n"
            "Alle verplichte velden moeten ingevuld zijn.\n"
            "Lege waarden worden automatisch overgeslagen."
        ))

        field_list = QListWidget()
        layout.addWidget(field_list)

        required = set(self.REQUIRED_FIELDS)

        for field in layer.fields():
            name = field.name()

            if name.lower() == "fid":
                continue

            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setCheckState(Qt.CheckState.Checked)

            if name in required:
                item.setText(f"{name} (verplicht)")
                item.setFlags(
                    item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable
                )
            else:
                item.setText(name)
                item.setFlags(
                    item.flags() | Qt.ItemFlag.ItemIsUserCheckable
                )

            field_list.addItem(item)

        button_layout = QHBoxLayout()

        select_all = QPushButton("Alles selecteren")
        deselect_optional = QPushButton(
            "Optionele velden uitvinken"
        )

        def update_selection(checked):
            for i in range(field_list.count()):
                item = field_list.item(i)
                name = item.data(Qt.ItemDataRole.UserRole)

                if name not in required:
                    item.setCheckState(
                        Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
                    )

        select_all.clicked.connect(
            lambda: update_selection(True)
        )

        deselect_optional.clicked.connect(
            lambda: update_selection(False)
        )

        button_layout.addWidget(select_all)
        button_layout.addWidget(deselect_optional)
        layout.addLayout(button_layout)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )

        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None

        selected_fields = []

        for i in range(field_list.count()):
            item = field_list.item(i)
            name = item.data(Qt.ItemDataRole.UserRole)

            if name in required or item.checkState() == Qt.CheckState.Checked:
                selected_fields.append(name)

        return selected_fields
    
    def export_layer_to_geojson(
            self,
            layer,
            output_path,
            target_crs,
            selected_only=False,
            selected_fields=None
        ):
        project = QgsProject.instance()
        source_crs = layer.crs()
        if not source_crs.isValid() or not target_crs.isValid():
            raise ValueError("Bron- of doel-CRS is ongeldig.")
        if target_crs.mapUnits() != QgsUnitTypes.DistanceMeters:
            raise ValueError("Doel-CRS gebruikt geen meters; 1 cm segmentering is dan ongeldig.")
        from_source = None if source_crs == target_crs else QgsCoordinateTransform(source_crs, target_crs, project)
        features = layer.selectedFeatures() if selected_only else layer.getFeatures()
        seen = {}
        errors = []
        exported = []
        z_filled = 0
        curved_count = 0
        for feat in features:
            fid = feat.id()
            for field_name in self.REQUIRED_FIELDS:
                if field_name == self.ASSET_FIELD:
                    continue
                value = feat[field_name]
                if self.is_empty(value):
                    errors.append(
                        f"Feature {fid}: verplicht veld "
                        f"'{field_name}' is niet ingevuld."
                    )
            raw_asset = feat[self.ASSET_FIELD]
            asset = None if self.is_empty(raw_asset) else str(raw_asset).strip()
            label = f"Feature {fid}, assetId.identificator={asset!r}"
            if asset is None:
                errors.append(f"{label}: verplichte identificator ontbreekt.")
            elif asset in seen:
                errors.append(f"{label}: dubbele identificator; ook feature {seen[asset]}.")
            else:
                seen[asset] = fid
            try:
                geom = QgsGeometry(feat.geometry())
                if geom.isNull() or geom.isEmpty():
                    raise ValueError("Geometrie ontbreekt of is leeg.")
                # Eerst transformeren: segmentering op 1 cm gebeurt in Lambert-meters.
                if from_source is not None:
                    geom.transform(from_source)
                geom, curved = self.normalize_geometry(geom)
                geometry, filled = self.geometry_json(geom, target_crs.authid())
                properties = {}

                # Gebruik uitsluitend de geselecteerde velden.
                # Zonder selectie worden alle velden behalve fid gebruikt.
                if selected_fields is None:
                    selected_fields = [
                        field.name()
                        for field in layer.fields()
                        if field.name().lower() != "fid"
                    ]

                for name in selected_fields:

                    # fid nooit exporteren
                    if name.lower() == "fid":
                        continue

                    value = feat[name]

                    # NULL, None en lege tekstwaarden overslaan
                    if self.is_empty(value):
                        continue

                    # Enkel ingevulde waarden exporteren
                    properties[name] = self.convert_value(value)
                exported.append({"type": "Feature", "geometry": geometry, "properties": properties})
                z_filled += filled
                curved_count += int(curved)
            except Exception as exc:
                errors.append(f"{label}: {exc}")
        if errors:
            raise ValueError(f"{len(errors)} fout(en) gevonden:\n\n" + "\n\n".join(errors))
        if not exported:
            raise ValueError("Geen features om te exporteren.")
        result = {"type": "FeatureCollection", "name": layer.name(), "features": exported}
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", suffix=".geojson", prefix=".export_",
                dir=os.path.dirname(os.path.abspath(output_path)), delete=False,
            ) as file:
                temp_path = file.name
                json.dump(result, file, ensure_ascii=False, indent=2, allow_nan=False)
            os.replace(temp_path, output_path)
            temp_path = None
        finally:
            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)
        return len(exported), z_filled, curved_count
