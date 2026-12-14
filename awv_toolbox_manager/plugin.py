"""AWV Toolbox Manager voor QGIS 4.x.

Deze module verzorgt het beheerscherm en de updatecontrole van de Manager.

Huidige mogelijkheden (versie 0.2.0):
    * Een lokale catalogus van AWV-tools tonen uit ``tools.json``.
    * De HTTPS-URL van ``releases.json`` bewaren in QGIS-instellingen.
    * Bij het opstarten of op verzoek controleren of de Manager een update heeft.

Nog niet beschikbaar:
    * Installeren of bijwerken van afzonderlijke tools.
    * Automatisch ophalen van de toolcatalogus uit GitHub.
    * Authenticatie voor private GitHub-repositories.

Onderhoudsafspraak:
    Houd VERSION en het versienummer in metadata.txt gelijk. De externe
    releases.json bevat de gepubliceerde Manager-versie onder ``version``.
"""

import json
import re
from pathlib import Path
from urllib.parse import urlparse

from qgis.PyQt.QtCore import QSettings, QTimer, QUrl, Qt
from qgis.PyQt.QtGui import QAction
from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox, QCheckBox, QTableWidget,
    QTableWidgetItem, QHeaderView, QTabWidget, QWidget,
)
from qgis.PyQt.QtNetwork import QNetworkRequest
from qgis.core import Qgis, QgsNetworkAccessManager, QgsMessageLog

# De versie van deze lokaal geïnstalleerde Manager.
VERSION = '0.2.0'

# Eigen naamruimte voor instellingen: vermijdt conflicten met andere plugins.
PREFIX = 'awv_toolbox_manager/'

# Voorlopig staat de catalogus naast plugin.py, niet op een externe server.
CATALOG_PATH = Path(__file__).parent / 'tools.json'


def version_tuple(value):
    """Zet een versie zoals '0.2.0' om naar (0, 2, 0).

    Een ongeldige versie levert een lege tuple op. Daardoor wordt een
    ongeldige externe versie niet als geldige update beschouwd.
    """
    if not isinstance(value, str) or not re.fullmatch(r'\d+\.\d+\.\d+', value):
        return ()
    return tuple(map(int, value.split('.')))


class AWVToolboxManager:
    """Koppelt de AWV-toolcatalogus en updatecontrole aan de QGIS-interface."""

    def __init__(self, iface):
        """Bewaar de QGIS-interface en initialiseer netwerk- en vensterstatus."""
        self.iface = iface
        self.settings = QSettings()

        # De QGIS-netwerkbeheerder houdt rekening met QGIS-netwerkinstellingen.
        self.manager = QgsNetworkAccessManager.instance()
        self.reply = None  # Maximaal één lopende updatecontrole.
        self.action = None
        self.dialog = None
        self.status_label = None
        self.table = None

    def initGui(self):
        """Voeg het menu toe en plan eventueel een updatecontrole bij opstart."""
        self.action = QAction('AWV Toolbox beheren', self.iface.mainWindow())
        self.action.triggered.connect(self.show_dialog)
        self.iface.addPluginToMenu('AWV Toolbox', self.action)

        # Drie seconden vertraging zodat QGIS eerst kan opstarten.
        if self.settings.value(PREFIX + 'auto_check', True, type=bool):
            QTimer.singleShot(3000, self.check_updates)

    def unload(self):
        """Ruim de menuactie, een lopend verzoek en het beheerscherm op."""
        if self.action:
            self.iface.removePluginMenu('AWV Toolbox', self.action)
        if self.reply is not None:
            self.reply.abort()
            self.reply = None
        if self.dialog:
            self.dialog.close()
            self.dialog = None

    def load_catalog(self):
        """Lees de lokale catalogus en geef een lijst met toolbeschrijvingen terug."""
        try:
            data = json.loads(CATALOG_PATH.read_text(encoding='utf-8'))
            tools = data.get('tools', [])
            if not isinstance(tools, list):
                raise ValueError('tools moet een lijst zijn')
            return tools
        except (OSError, ValueError, TypeError) as exc:
            self.notify('Toolcatalogus niet beschikbaar: ' + str(exc), Qgis.Warning)
            return []

    def refresh_table(self):
        """Ververs de tabel zonder plugins te installeren of te wijzigen."""
        if self.table is None:
            return

        tools = self.load_catalog()
        self.table.setRowCount(len(tools))
        for row, tool in enumerate(tools):
            if not isinstance(tool, dict):
                tool = {}
            values = [
                str(tool.get('name', 'Onbekend')),
                str(tool.get('type', 'Onbekend')),
                str(tool.get('version', '-')),
                # De Manager controleert lokale installaties nog niet.
                'Catalogus (nog niet geïnstalleerd via Manager)',
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row, col, item)

            # Bewust uitgeschakeld tot veilige installatie is geïmplementeerd.
            button = QPushButton('Installeren (binnenkort)')
            button.setEnabled(False)
            self.table.setCellWidget(row, 4, button)
        self.table.resizeColumnsToContents()

    def show_dialog(self):
        """Open één beheervenster met de tabs Tools en Instellingen en updates."""
        if self.dialog is not None:
            self.dialog.raise_()
            self.dialog.activateWindow()
            return

        dialog = QDialog(self.iface.mainWindow())
        self.dialog = dialog
        dialog.setWindowTitle('AWV Toolbox Manager')
        dialog.resize(850, 460)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel('AWV Toolbox Manager | versie ' + VERSION))
        tabs = QTabWidget()
        layout.addWidget(tabs)

        # Tab 1: overzicht van tools uit de meegeleverde catalogus.
        tools_tab = QWidget()
        tools_layout = QVBoxLayout(tools_tab)
        tools_layout.addWidget(QLabel(
            'Beschikbare tools uit de meegeleverde catalogus. '
            'Installatie volgt in een volgende versie.'
        ))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(['Tool', 'Type', 'Versie', 'Status', 'Actie'])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        tools_layout.addWidget(self.table)
        refresh = QPushButton('Catalogus vernieuwen')
        refresh.clicked.connect(self.refresh_table)
        tools_layout.addWidget(refresh)
        tabs.addTab(tools_tab, 'Tools')

        # Tab 2: de updatebron en de keuze voor automatische controles.
        settings_tab = QWidget()
        settings_layout = QVBoxLayout(settings_tab)
        settings_layout.addWidget(QLabel('HTTPS-URL van releases.json (manager-updates):'))
        url_input = QLineEdit(self.settings.value(PREFIX + 'manifest_url', '', type=str))
        url_input.setPlaceholderText('https://raw.githubusercontent.com/.../main/releases.json')
        settings_layout.addWidget(url_input)
        auto = QCheckBox('Automatisch controleren bij QGIS-start')
        auto.setChecked(self.settings.value(PREFIX + 'auto_check', True, type=bool))
        settings_layout.addWidget(auto)
        settings_layout.addWidget(QLabel(
            'Gebruik geen toegangstokens in URLs. '
            'Private GitHub-toegang is nog niet ingericht.'
        ))
        self.status_label = QLabel('Nog geen controle uitgevoerd in dit venster.')
        self.status_label.setWordWrap(True)
        settings_layout.addWidget(self.status_label)
        buttons = QHBoxLayout()
        save = QPushButton('Instellingen opslaan')
        check = QPushButton('Nu controleren')
        buttons.addWidget(save)
        buttons.addWidget(check)
        settings_layout.addLayout(buttons)
        settings_layout.addStretch()
        tabs.addTab(settings_tab, 'Instellingen en updates')

        def save_settings():
            """Valideer de URL en bewaar de instellingen van dit venster."""
            value = url_input.text().strip()
            parsed = urlparse(value)
            # Geen queryparameters: tokens mogen niet in de URL terechtkomen.
            if value and (
                parsed.scheme != 'https' or not parsed.netloc
                or parsed.username or parsed.password or parsed.query
            ):
                QMessageBox.warning(
                    dialog, 'Ongeldige URL',
                    'Gebruik een HTTPS-URL zonder queryparameters of tokens.'
                )
                return False
            self.settings.setValue(PREFIX + 'manifest_url', value)
            self.settings.setValue(PREFIX + 'auto_check', auto.isChecked())
            self.status_label.setText('Instellingen opgeslagen.')
            return True

        save.clicked.connect(save_settings)
        check.clicked.connect(lambda: self.check_updates() if save_settings() else None)
        dialog.finished.connect(self._dialog_closed)
        self.refresh_table()
        dialog.show()

    def _dialog_closed(self, _result):
        """Verwijder verwijzingen naar widgets van het gesloten venster."""
        self.dialog = None
        self.status_label = None
        self.table = None

    def check_updates(self):
        """Vraag asynchroon het HTTPS-manifest met de Manager-versie op."""
        url = self.settings.value(PREFIX + 'manifest_url', '', type=str).strip()
        if not url:
            self.notify('Stel eerst een manifest-URL in.', Qgis.Warning)
            return
        parsed = urlparse(url)
        if (
            parsed.scheme != 'https' or not parsed.netloc
            or parsed.username or parsed.password or parsed.query
        ):
            self.notify('Gebruik een HTTPS-URL zonder tokens of queryparameters.', Qgis.Warning)
            return
        if self.reply is not None:
            return  # Vermijd overlappende controles.

        request = QNetworkRequest(QUrl(url))
        request.setRawHeader(b'Accept', b'application/json')
        self.reply = self.manager.get(request)
        self.reply.finished.connect(self._finished)

    def _finished(self):
        """Verwerk de HTTP-reactie en vergelijk de externe en lokale versie."""
        reply = self.reply
        self.reply = None
        if reply is None:
            return
        try:
            status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            error = reply.error()
            # In Qt6 is NetworkError een enum; .value bevat de foutcode.
            code = getattr(error, 'value', error)
            message = reply.errorString()
            body = bytes(reply.readAll())
            if code != 0 or (status is not None and int(status) >= 400):
                detail = f'HTTP={status}, Qt={code}, melding={message}'
                QgsMessageLog.logMessage(detail, 'AWV Toolbox', Qgis.Warning)
                self.notify('Updatecontrole mislukt: ' + detail, Qgis.Warning, 15)
                return

            data = json.loads(body.decode('utf-8'))
            remote = data['version']
            if not version_tuple(remote):
                raise ValueError('Versie moet X.Y.Z zijn')
            # Alleen een melding: de Manager installeert nog geen updates.
            if version_tuple(remote) > version_tuple(VERSION):
                self.notify('Nieuwe Manager-versie beschikbaar: ' + remote, Qgis.Info, 12)
            else:
                self.notify('AWV Toolbox Manager is actueel (' + VERSION + ').', Qgis.Success)
        except (ValueError, KeyError, TypeError, UnicodeError) as exc:
            self.notify('Ongeldig manifest of antwoord: ' + str(exc), Qgis.Warning)
        finally:
            reply.deleteLater()

    def notify(self, text, level=Qgis.Info, duration=6):
        """Toon een QGIS-melding en werk de status in het venster bij."""
        self.iface.messageBar().pushMessage('AWV Toolbox', text, level=level, duration=duration)
        if self.status_label is not None:
            self.status_label.setText(text)
