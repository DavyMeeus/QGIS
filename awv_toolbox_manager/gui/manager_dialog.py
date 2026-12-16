"""Het QGIS-beheerscherm: tooloverzicht en instellingen.

De GUI verwerkt geen netwerkantwoorden zelf: callbacks gaan naar plugin.py.
"""
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QCheckBox, QMessageBox, QTabWidget, QWidget,
    QTableWidget, QTableWidgetItem, QHeaderView,
)
from ..utils.version_utils import VERSION, PREFIX, DEFAULT_CATALOG, valid_url


class ManagerDialog(QDialog):
    """Toon toolmetadata; installatieknoppen blijven uitgeschakeld."""
    def __init__(self, settings, refresh_callback, check_callback, download_callback, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.refresh_callback = refresh_callback
        self.check_callback = check_callback
        self.download_callback = download_callback
        self.setWindowTitle('AWV Toolbox Manager ' + VERSION)
        self.resize(900, 480)
        root = QVBoxLayout(self)
        tabs = QTabWidget()
        root.addWidget(tabs)

        tools_tab = QWidget()
        tl = QVBoxLayout(tools_tab)
        tl.addWidget(QLabel('Tools uit GitHub. Installatie is nog niet beschikbaar.'))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(['Naam', 'Type', 'Versie', 'Status', 'Actie'])
        # ============================================================
        # TABEL - AUTOMATISCHE KOLOMBREEDTES
        # ============================================================

        header = self.table.horizontalHeader()

        # Naam: automatisch aanpassen aan inhoud
        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )

        # Type: automatisch aanpassen
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )

        # Versie: automatisch aanpassen
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )

        # Status: beschikbare ruimte gebruiken
        header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.Stretch
        )

        # Actie: breed genoeg voor de volledige knop
        header.setSectionResizeMode(
            4, QHeaderView.ResizeMode.Fixed
        )

        self.table.setColumnWidth(4, 180)

        # Voorkom dat de laatste kolom automatisch uitrekt
        header.setStretchLastSection(False)
        tl.addWidget(self.table)
        refresh = QPushButton('Catalogus ophalen van GitHub')
        refresh.clicked.connect(refresh_callback)
        tl.addWidget(refresh)
        tabs.addTab(tools_tab, 'Tools')

        settings_tab = QWidget()
        sl = QVBoxLayout(settings_tab)
        sl.addWidget(QLabel('HTTPS-URL releases.json (Manager):'))
        self.release_url = QLineEdit(settings.value(PREFIX + 'manifest_url', '', type=str))
        sl.addWidget(self.release_url)
        sl.addWidget(QLabel('HTTPS-URL config/tools.json (toolcatalogus):'))
        self.catalog_url = QLineEdit(settings.value(PREFIX + 'catalog_url', DEFAULT_CATALOG, type=str))
        sl.addWidget(self.catalog_url)
        self.auto = QCheckBox('Automatisch controleren bij opstarten')
        self.auto.setChecked(settings.value(PREFIX + 'auto_check', True, type=bool))
        sl.addWidget(self.auto)
        sl.addWidget(QLabel('Private GitHub-authenticatie is nog niet beschikbaar. Geen tokens in URLs.'))
        self.status = QLabel('Klaar voor controle.')
        self.status.setWordWrap(True)
        sl.addWidget(self.status)
        buttons = QHBoxLayout()
        save = QPushButton('Instellingen opslaan')
        check = QPushButton('Alles controleren')
        buttons.addWidget(save)
        buttons.addWidget(check)
        sl.addLayout(buttons)
        sl.addStretch()
        tabs.addTab(settings_tab, 'Instellingen en updates')
        save.clicked.connect(self.save_settings)
        check.clicked.connect(self._check)

    def save_settings(self):
        """Controleer en bewaar beide URLs en de automatische controle."""
        release = self.release_url.text().strip()
        catalog = self.catalog_url.text().strip()
        if (release and not valid_url(release)) or not valid_url(catalog):
            QMessageBox.warning(self, 'Ongeldige URL', 'Gebruik HTTPS zonder tokens of queryparameters.')
            return False
        self.settings.setValue(PREFIX + 'manifest_url', release)
        self.settings.setValue(PREFIX + 'catalog_url', catalog)
        self.settings.setValue(PREFIX + 'auto_check', self.auto.isChecked())
        self.status.setText('Instellingen opgeslagen.')
        return True

    def _check(self):
        """Controleer pas nadat gewijzigde instellingen zijn opgeslagen."""
        if self.save_settings():
            self.check_callback()

    def render_tools(self, tools, status_fn):
        """
        Toont de beschikbare tools in de AWV Toolbox Manager.

        Functionaliteiten:
        - Toolgegevens weergeven.
        - Lokale installatiestatus tonen.
        - Downloadknoppen toevoegen.
        - Kolombreedtes automatisch aanpassen.
        """

        # ========================================================
        # 1. AANTAL RIJEN INSTELLEN
        # ========================================================

        self.table.setRowCount(len(tools))

        # ========================================================
        # 2. TOOLS TOEVOEGEN
        # ========================================================

        for row, tool in enumerate(tools):

            values = (
                tool['name'],
                tool['type'],
                tool['version'],
                status_fn(tool)
            )

            # Gegevens in de tabel plaatsen
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))

                # Voorkom dat gebruikers de waarden aanpassen
                item.setFlags(
                    item.flags() & ~Qt.ItemFlag.ItemIsEditable
                )

                self.table.setItem(row, col, item)

            # ====================================================
            # 3. ACTIEKNOP TOEVOEGEN
            # ====================================================

            available = bool(
                tool.get('release_url')
                and tool.get('sha256')
            )

            button = QPushButton(
                'Update voorbereiden'
                if available
                else 'Geen release'
            )

            button.setEnabled(available)

            if available:
                button.clicked.connect(
                    lambda checked=False, item=tool:
                    self.download_callback(item)
                )

            self.table.setCellWidget(row, 4, button)

        # ========================================================
        # 4. KOLOMBREEDTES INSTELLEN
        # ========================================================

        header = self.table.horizontalHeader()

        # Naam, type en versie aanpassen aan inhoud
        for col in (0, 1, 2):
            header.setSectionResizeMode(
                col,
                QHeaderView.ResizeMode.ResizeToContents
            )

        # Status gebruikt de resterende ruimte
        header.setSectionResizeMode(
            3,
            QHeaderView.ResizeMode.Stretch
        )

        # Actieknoppen krijgen een vaste breedte
        header.setSectionResizeMode(
            4,
            QHeaderView.ResizeMode.Fixed
        )

        self.table.setColumnWidth(4, 180)

        # Laat de laatste kolom niet automatisch uitrekken
        header.setStretchLastSection(False)
