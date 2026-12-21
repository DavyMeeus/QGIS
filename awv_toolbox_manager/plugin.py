"""AWV Toolbox Manager: kleine QGIS-controller.

Verantwoordelijkheden:
1. QGIS-menu registreren en verwijderen.
2. Beheerscherm openen.
3. GitHub-gegevens laten ophalen door de netwerkservice.
4. Gevalideerde resultaten aan het beheerscherm doorgeven.

Nieuwe installatiefuncties horen later in een aparte service.
"""
from pathlib import Path
from qgis.PyQt.QtCore import QSettings, QTimer
from qgis.PyQt.QtGui import QAction, QIcon
from qgis.core import Qgis, QgsMessageLog
from .gui.manager_dialog import ManagerDialog
from .gui.toolbar_manager import AWVToolbarManager
from .services.github_service import GitHubService
from .services.release_download_service import ReleaseDownloadService
from .services.catalog_service import parse_catalog
from .services.update_service import describe_release
from .services.installation_service import display_status
from .services.install_workflow import prepare_update
from .services.auto_update_service import schedule_after_exit
from .utils.version_utils import PREFIX, DEFAULT_CATALOG, DEFAULT_MANIFEST, VERSION, version_tuple


class AWVToolboxManager:
    """QGIS-plugincontroller; bevat geen GUI-layout of JSON-parser."""
    def __init__(self, iface):
        self.iface = iface
        self.settings = QSettings()
        self.github = GitHubService()
        self.downloader = ReleaseDownloadService()
        self.action = None
        self.dialog = None
        self.tools = []
        self.pending_update = None
        self.toolbar_manager = None
        self.manager_release = None
        self.manager_download_busy = False

    def initGui(self):
        """Voeg AWV-menu en centrale werkbalk toe en plan updatecontrole."""

        # SVG-icoon van de AWV Toolbox Manager.
        icon_path = (
                Path(__file__).resolve().parent
                / "icons"
                / "icon.svg"
        )

        # Maak de actie met het AWV-logo.
        self.action = QAction(
            QIcon(str(icon_path)),
            "AWV Toolbox beheren",
            self.iface.mainWindow()
        )

        self.action.setToolTip("AWV Toolbox beheren")
        self.action.triggered.connect(self.show_dialog)

        # Voeg de actie toe aan het QGIS-menu.
        self.iface.addPluginToMenu("AWV Toolbox", self.action)

        # Maak de centrale AWV-werkbalk.
        self.toolbar_manager = AWVToolbarManager(
            self.iface,
            self.action
        )
        self.toolbar_manager.start()

        # Toon het resultaat van een eventuele vorige update.
        self._show_previous_update_result()

        # Controleer automatisch op updates.
        if self.settings.value(
                PREFIX + "auto_check",
                True,
                type=bool
        ):
            QTimer.singleShot(3000, self.check_all)

    def unload(self):
        """Verwijder menu en stop lopende netwerkverzoeken."""
        if self.toolbar_manager:
            self.toolbar_manager.stop()
            self.toolbar_manager = None
        if self.action:
            self.iface.removePluginMenu('AWV Toolbox', self.action)
        self.github.stop()
        self.downloader.stop()
        if self.dialog:
            self.dialog.close()
            self.dialog = None

    def show_dialog(self):
        """Open maximaal een beheerscherm tegelijk."""
        if self.dialog:
            self.dialog.raise_()
            self.dialog.activateWindow()
            return
        dialog = ManagerDialog(self.settings, self.check_catalog, self.check_all,
                               self.download_tool, self.iface.mainWindow(),
                                 self.download_manager_update)
        self.dialog = dialog
        dialog.finished.connect(self._dialog_closed)
        dialog.render_tools(self.tools, display_status)
        dialog.render_manager_update(self.manager_release, self.manager_download_busy)
        dialog.show()
        self.check_catalog()

    def _dialog_closed(self, _result):
        """Laat QGIS het venster later opnieuw openen."""
        self.dialog = None

    def notify(self, message, level=Qgis.Info):
        """Meld resultaten in QGIS-berichtenbalk en logboek."""
        self.iface.messageBar().pushMessage('AWV Toolbox', message, level=level, duration=12)
        QgsMessageLog.logMessage(message, 'AWV Toolbox', level)
        if self.dialog:
            self.dialog.status.setText(message)

    def check_all(self):
        """Controleer catalogus en optioneel de managerversie."""
        self.check_catalog()
        release = self.settings.value(PREFIX + 'manifest_url', DEFAULT_MANIFEST, type=str).strip()
        if release:
            self.github.request('release', release, self._handle_response)

    def check_catalog(self):
        """Haal toolmetadata op zonder plugins te downloaden."""
        url = self.settings.value(PREFIX + 'catalog_url', DEFAULT_CATALOG, type=str).strip()
        self.github.request('catalog', url, self._handle_response)

    def _handle_response(self, kind, data, error):
        """Valideer netwerkresultaat en werk de juiste GUI-onderdelen bij."""
        if error:
            self.notify(kind + ': ' + error, Qgis.Warning)
            return
        try:
            if kind == 'catalog':
                self.tools = parse_catalog(data)
                if self.dialog:
                    self.dialog.render_tools(self.tools, display_status)
                self.notify(f'GitHub-catalogus geladen: {len(self.tools)} tools.', Qgis.Success)
            elif kind == 'release':
                message, current = describe_release(data)
                self.manager_release = None
                if not current:
                    from .services.self_update_service import manifest_to_tool
                    self.manager_release = manifest_to_tool(data)
                if self.dialog:
                    self.dialog.render_manager_update(self.manager_release, self.manager_download_busy)
                self.notify(message, Qgis.Success if current else Qgis.Info)
        except (ValueError, TypeError) as exc:
            self.notify(kind + ': ongeldig manifest: ' + str(exc), Qgis.Warning)

    def download_manager_update(self):
        """Download een nieuwere Manager via dezelfde veilige workflow."""
        from qgis.PyQt.QtWidgets import QMessageBox
        tool = self.manager_release
        if self.manager_download_busy or not tool:
            return
        if version_tuple(tool['version']) <= version_tuple(VERSION):
            return
        answer = QMessageBox.question(
            self.dialog, 'Manager bijwerken',
            f"AWV Toolbox Manager {tool['version']} downloaden en na het afsluiten van QGIS installeren?\n"
            'De vorige installatie wordt als reservekopie bewaard.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.manager_download_busy = True
        if self.dialog:
            self.dialog.render_manager_update(tool, True)
        self.downloader.download(tool, self._manager_download_finished)

    def _manager_download_finished(self, tool_id, path, error):
        self.manager_download_busy = False
        if self.dialog:
            self.dialog.render_manager_update(self.manager_release, False)
        if error:
            self.notify('Manager-download mislukt: ' + error, Qgis.Warning)
            return
        try:
            job = prepare_update(self.manager_release, path)
            self.pending_update = schedule_after_exit(job)
            self.manager_release = None
            if self.dialog:
                self.dialog.render_manager_update(None, False, pending=True)
            self.notify('Manager-update voorbereid. Sluit QGIS volledig af om versie ' +
                        self.manager_release_version(job) + ' te installeren.', Qgis.Success)
        except Exception as exc:
            self.notify('Manager-update niet voorbereid: ' + str(exc), Qgis.Warning)
        finally:
            from pathlib import Path
            Path(path).unlink(missing_ok=True)

    @staticmethod
    def manager_release_version(job):
        import json
        return json.loads(job.read_text(encoding='utf-8'))['version']

    def download_tool(self, tool):
        """Vraag toestemming voor download, zonder installatie of update."""
        from qgis.PyQt.QtWidgets import QMessageBox
        answer = QMessageBox.question(
            self.dialog, 'GitHub Release downloaden',
            f"ZIP voor {tool['name']} ({tool['version']}) downloaden en controleren?\n"
            'Na controle wordt de update automatisch geïnstalleerd zodra QGIS volledig afsluit.\n'
            'De oude versie wordt eerst als reservekopie bewaard. Nu doorgaan?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.downloader.download(tool, self._download_finished)

    def _download_finished(self, tool_id, path, error):
        """Meld waar het gevalideerde pakket tijdelijk is opgeslagen."""
        if error:
            self.notify(f'{tool_id}: download mislukt: {error}', Qgis.Warning)
        else:
            tool = next((t for t in self.tools if t['id'] == tool_id), None)
            if tool is None:
                self.notify('Tool niet meer in catalogus; installatie niet voorbereid.', Qgis.Warning)
                return
            try:
                job = prepare_update(tool, path)
                result_path = schedule_after_exit(job)
                self.pending_update = result_path
                self.notify(f'{tool_id}: update gepland. Sluit QGIS volledig af; bij de volgende start is de nieuwe versie beschikbaar.', Qgis.Success)
            except Exception as exc:
                self.notify(f'{tool_id}: voorbereiding mislukt: {exc}', Qgis.Warning)
            finally:
                from pathlib import Path
                Path(path).unlink(missing_ok=True)

    def _show_previous_update_result(self):
        """Lees de status van een vorige automatische update bij opstart."""
        import json
        from pathlib import Path
        from qgis.core import QgsApplication
        root = Path(QgsApplication.qgisSettingsDirPath()) / 'awv_pending_updates'
        if not root.is_dir():
            return
        for result in root.glob('*/result.json'):
            try:
                data = json.loads(result.read_text(encoding='utf-8'))
                self.notify(data.get('message', 'Update afgerond'),
                            Qgis.Success if data.get('ok') else Qgis.Warning)
                result.unlink()
            except (OSError, ValueError):
                pass
