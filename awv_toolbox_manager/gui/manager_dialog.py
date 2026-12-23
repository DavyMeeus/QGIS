"""Het QGIS-beheerscherm: tooloverzicht en instellingen.

De GUI verwerkt geen netwerkantwoorden zelf: callbacks gaan naar plugin.py.
"""
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QCheckBox, QMessageBox, QTabWidget, QWidget,
    QTableWidget, QTableWidgetItem, QHeaderView,
)
from ..utils.version_utils import VERSION, PREFIX, DEFAULT_CATALOG, DEFAULT_MANIFEST, valid_url


class ManagerDialog(QDialog):
    """Toon toolmetadata en beschikbare installatieacties."""
    def __init__(self, settings, refresh_callback, check_callback, download_callback, parent=None, manager_update_callback=None):
        super().__init__(parent)
        self.settings = settings
        self.refresh_callback = refresh_callback
        self.check_callback = check_callback
        self.download_callback = download_callback
        self.manager_update_callback = manager_update_callback
        self.setWindowTitle('AWV Toolbox Manager ' + VERSION)
        self.resize(1250, 520)
        root = QVBoxLayout(self)
        tabs = QTabWidget()
        root.addWidget(tabs)

        tools_tab = QWidget()
        tl = QVBoxLayout(tools_tab)
        tl.addWidget(QLabel('Beheer en update AWV-tools via GitHub Releases. Installaties gebeuren na het afsluiten van QGIS.'))
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(['Naam', 'Type', 'Geïnstalleerd', 'Beschikbaar', 'Status', 'Actie'])
        self.table.horizontalHeader().setStretchLastSection(False)
        tl.addWidget(self.table)
        refresh = QPushButton('Catalogus ophalen van GitHub')
        refresh.clicked.connect(refresh_callback)
        tl.addWidget(refresh)
        tabs.addTab(tools_tab, 'Tools')

        settings_tab = QWidget()
        sl = QVBoxLayout(settings_tab)
        sl.addWidget(QLabel('AWV Toolbox Manager: geinstalleerde versie ' + VERSION))
        self.manager_update_status = QLabel('Nog niet gecontroleerd.')
        sl.addWidget(self.manager_update_status)
        self.manager_update_button = QPushButton('Manager bijwerken na afsluiten')
        self.manager_update_button.setEnabled(False)
        self.manager_update_button.clicked.connect(self._manager_update)
        sl.addWidget(self.manager_update_button)
        sl.addWidget(QLabel('HTTPS-URL releases.json (Manager):'))
        self.release_url = QLineEdit(settings.value(PREFIX + 'manifest_url', DEFAULT_MANIFEST, type=str))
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

    def _manager_update(self):
        if self.manager_update_callback:
            self.manager_update_callback()

    def render_manager_update(self, tool, busy=False, pending=False):
        """Toon een actie uitsluitend bij een gecontroleerde nieuwere release."""
        if pending:
            self.manager_update_status.setText('Update gepland. Sluit QGIS volledig af.')
        elif busy:
            self.manager_update_status.setText('Manager-update wordt gedownload...')
        elif tool:
            self.manager_update_status.setText('Beschikbaar: ' + tool['version'])
        else:
            self.manager_update_status.setText('Geen nieuwe, volledig gevalideerde release beschikbaar.')
        self.manager_update_button.setEnabled(bool(tool) and not busy and not pending)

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
        """Toon lokale en beschikbare versies afzonderlijk.

        Ontwikkelkoppelingen blijven beschermd; alleen veilige acties
        krijgen een ingeschakelde knop.
        """
        from ..services.installation_service import inspect_plugin
        from ..utils.version_utils import version_tuple

        self.table.setRowCount(len(tools))
        for row, tool in enumerate(tools):
            is_plugin = tool.get('type') == 'plugin'
            info = inspect_plugin(tool['id']) if is_plugin else None
            is_symlink = bool(info and info.get('symlink'))
            installed = bool(info and info.get('status') == 'aanwezig')
            local_version = str(info.get('version') or 'Onbekend') if installed else 'Niet geïnstalleerd'
            available_version = str(tool.get('version') or 'Onbekend')
            has_release = bool(tool.get('release_url') and tool.get('sha256'))
            update_available = bool(
                installed and version_tuple(info.get('version') or '0')
                < version_tuple(available_version)
            )
            same_version = bool(
                installed and version_tuple(info.get('version') or '0')
                == version_tuple(available_version)
            )
            can_install = bool(is_plugin and info and info.get('status') == 'ontbreekt')
            enabled = bool(has_release and not is_symlink and (update_available or can_install))

            if is_symlink:
                status = 'Ontwikkelkoppeling: update beschikbaar' if update_available else 'Ontwikkelkoppeling'
                label = 'Ontwikkelkoppeling'
            elif installed and update_available:
                status, label = 'Update beschikbaar', 'Bijwerken na afsluiten'
            elif installed and same_version:
                status, label = 'Actueel', 'Actueel'
            elif installed:
                status, label = 'Lokaal nieuwer', 'Lokaal nieuwer'
            elif can_install:
                status = 'Niet geïnstalleerd' if has_release else 'Geen release beschikbaar'
                label = 'Installeren na afsluiten' if has_release else 'Geen release'
            else:
                status, label = status_fn(tool), 'Controle nodig'

            values = (tool['name'], tool['type'], local_version,
                      available_version, status)
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row, col, item)

            button = QPushButton(label)
            button.setEnabled(enabled)
            if enabled:
                button.clicked.connect(
                    lambda checked=False, item=tool: self.download_callback(item)
                )
            self.table.setCellWidget(row, 5, button)

        header = self.table.horizontalHeader()
        for col in (0, 1, 2, 3):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(5, 205)
        header.setStretchLastSection(False)
