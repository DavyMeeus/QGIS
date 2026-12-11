import json
import re
from urllib.parse import urlparse

from qgis.PyQt.QtCore import QSettings, QTimer, QUrl
from qgis.PyQt.QtGui import QAction
from qgis.PyQt.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QMessageBox,
    QCheckBox,
)
from qgis.PyQt.QtNetwork import QNetworkRequest

from qgis.core import (
    Qgis,
    QgsNetworkAccessManager,
    QgsMessageLog,
)


VERSION = '0.1.0'
PREFIX = 'awv_toolbox_manager/'


# ============================================================
# VERSIEBEHEER
# ============================================================

def version_tuple(value):
    """
    Zet een versienummer om naar een tuple.

    Voorbeeld:
    0.1.0 -> (0, 1, 0)
    """

    if not isinstance(value, str):
        return ()

    if not re.fullmatch(r'\d+\.\d+\.\d+', value):
        return ()

    return tuple(int(part) for part in value.split('.'))


# ============================================================
# AWV TOOLBOX MANAGER
# ============================================================

class AWVToolboxManager:

    def __init__(self, iface):

        self.iface = iface

        self.settings = QSettings()

        # Gebruik de netwerkbeheerder van QGIS.
        self.manager = QgsNetworkAccessManager.instance()

        self.reply = None
        self.action = None
        self.latest = None

    # ========================================================
    # PLUGIN STARTEN
    # ========================================================

    def initGui(self):

        self.action = QAction(
            'AWV Toolbox beheren',
            self.iface.mainWindow()
        )

        self.action.triggered.connect(self.show_dialog)

        self.iface.addPluginToMenu(
            'AWV Toolbox',
            self.action
        )

        # Automatische updatecontrole bij het opstarten.
        if self.settings.value(
            PREFIX + 'auto_check',
            True,
            type=bool
        ):

            QTimer.singleShot(
                3000,
                self.check_updates
            )

    # ========================================================
    # PLUGIN STOPPEN
    # ========================================================

    def unload(self):

        if self.action:

            self.iface.removePluginMenu(
                'AWV Toolbox',
                self.action
            )

        if self.reply is not None:

            self.reply.abort()

    # ========================================================
    # BEHEERSCHERM
    # ========================================================

    def show_dialog(self):

        dialog = QDialog(
            self.iface.mainWindow()
        )

        dialog.setWindowTitle(
            'AWV Toolbox Manager'
        )

        dialog.resize(520, 230)

        layout = QVBoxLayout(dialog)

        # ----------------------------------------------------
        # Manifest URL
        # ----------------------------------------------------

        layout.addWidget(
            QLabel('HTTPS-URL van releases.json:')
        )

        url_input = QLineEdit(
            self.settings.value(
                PREFIX + 'manifest_url',
                '',
                type=str
            )
        )

        url_input.setPlaceholderText(
            'https://raw.githubusercontent.com/.../main/releases.json'
        )

        layout.addWidget(url_input)

        # ----------------------------------------------------
        # Automatische updates
        # ----------------------------------------------------

        auto = QCheckBox(
            'Controleer automatisch bij het opstarten van QGIS'
        )

        auto.setChecked(
            self.settings.value(
                PREFIX + 'auto_check',
                True,
                type=bool
            )
        )

        layout.addWidget(auto)

        # ----------------------------------------------------
        # Versieinformatie
        # ----------------------------------------------------

        layout.addWidget(
            QLabel(
                'Geïnstalleerde manager-versie: ' + VERSION
            )
        )

        layout.addWidget(
            QLabel(
                'Gebruik geen toegangstokens in de URL.'
            )
        )

        # ----------------------------------------------------
        # Knoppen
        # ----------------------------------------------------

        save = QPushButton(
            'Instellingen opslaan'
        )

        check = QPushButton(
            'Nu controleren'
        )

        layout.addWidget(save)
        layout.addWidget(check)

        # ----------------------------------------------------
        # Instellingen opslaan
        # ----------------------------------------------------

        def save_settings():

            value = url_input.text().strip()

            parsed = urlparse(value)

            if value and (
                parsed.scheme != 'https'
                or not parsed.netloc
                or parsed.username
                or parsed.password
                or parsed.query
            ):

                QMessageBox.warning(
                    dialog,
                    'Ongeldige URL',
                    'Gebruik een HTTPS-URL zonder token '
                    'of queryparameters.'
                )

                return False

            self.settings.setValue(
                PREFIX + 'manifest_url',
                value
            )

            self.settings.setValue(
                PREFIX + 'auto_check',
                auto.isChecked()
            )

            return True

        # ----------------------------------------------------
        # Handmatige controle
        # ----------------------------------------------------

        def run_check():

            if save_settings():

                dialog.accept()

                self.check_updates()

        save.clicked.connect(
            lambda: dialog.accept()
            if save_settings()
            else None
        )

        check.clicked.connect(run_check)

        dialog.exec()

    # ========================================================
    # UPDATES CONTROLEREN
    # ========================================================

    def check_updates(self):

        url = self.settings.value(
            PREFIX + 'manifest_url',
            '',
            type=str
        ).strip()

        if not url:

            self.notify(
                'Stel eerst een manifest-URL in.',
                Qgis.Warning
            )

            return

        parsed = urlparse(url)

        # Controleer de URL.
        if (
            parsed.scheme != 'https'
            or not parsed.netloc
            or parsed.username
            or parsed.password
            or parsed.query
        ):

            self.notify(
                'Gebruik een HTTPS-URL zonder token '
                'of queryparameters.',
                Qgis.Warning
            )

            return

        # Vermijd meerdere gelijktijdige controles.
        if self.reply is not None:
            return

        # Maak netwerkverzoek.
        request = QNetworkRequest(
            QUrl(url)
        )

        request.setRawHeader(
            b'Accept',
            b'application/json'
        )

        self.reply = self.manager.get(request)

        self.reply.finished.connect(
            self._finished
        )

    # ========================================================
    # ANTWOORD VAN GITHUB VERWERKEN
    # ========================================================

    def _finished(self):

        reply = self.reply

        self.reply = None

        if reply is None:
            return

        try:

            # ------------------------------------------------
            # Netwerkinformatie
            # ------------------------------------------------

            status = reply.attribute(
                QNetworkRequest.Attribute.HttpStatusCodeAttribute
            )

            error_code = reply.error().value

            error_text = reply.errorString()

            body = bytes(
                reply.readAll()
            )

            # ------------------------------------------------
            # Uitgebreide foutdiagnose
            # ------------------------------------------------

            details = (
                f'HTTP={status}, '
                f'Qt-foutcode={error_code}, '
                f'melding={error_text}'
            )

            # Schrijf diagnose naar QGIS-log.
            # De URL wordt niet gelogd om eventuele
            # gevoelige gegevens niet te tonen.

            QgsMessageLog.logMessage(
                details,
                'AWV Toolbox',
                (
                    Qgis.Warning
                    if error_code or (
                        status is not None
                        and int(status) >= 400
                    )
                    else Qgis.Info
                )
            )

            # ------------------------------------------------
            # Netwerkfout
            # ------------------------------------------------

            if error_code or (
                status is not None
                and int(status) >= 400
            ):

                self.notify(
                    'Updatecontrole mislukt: ' + details,
                    Qgis.Warning,
                    15
                )

                return

            # ------------------------------------------------
            # JSON verwerken
            # ------------------------------------------------

            data = json.loads(
                body.decode('utf-8')
            )

            version = data['version']

            if not version_tuple(version):

                raise ValueError(
                    'Versie moet formaat X.Y.Z hebben'
                )

            # ------------------------------------------------
            # Versies vergelijken
            # ------------------------------------------------

            if version_tuple(version) > version_tuple(VERSION):

                self.latest = data

                self.notify(
                    'Nieuwe AWV Toolbox Manager-versie '
                    'beschikbaar: ' + version,
                    Qgis.Info,
                    12
                )

            else:

                self.notify(
                    'AWV Toolbox Manager is actueel '
                    '(' + VERSION + ').',
                    Qgis.Success
                )

        # ----------------------------------------------------
        # Ongeldig JSON-bestand
        # ----------------------------------------------------

        except (
            ValueError,
            KeyError,
            TypeError,
            UnicodeError
        ) as exc:

            self.notify(
                'Ongeldig release-manifest of antwoord: '
                + str(exc),
                Qgis.Warning
            )

        # ----------------------------------------------------
        # Netwerkantwoord opruimen
        # ----------------------------------------------------

        finally:

            reply.deleteLater()

    # ========================================================
    # MELDINGEN IN QGIS
    # ========================================================

    def notify(
        self,
        text,
        level=Qgis.Info,
        duration=6
    ):

        self.iface.messageBar().pushMessage(
            'AWV Toolbox',
            text,
            level=level,
            duration=duration
        )