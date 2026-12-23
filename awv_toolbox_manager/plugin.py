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
from .services.batch_workflow import prepare_batch_job, load_registry, installed_common_version, save_registry_cache, DEFAULT_DEPENDENCIES_URL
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
        self.batch_context = None
        self._pending_dependency_tool = None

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
        self.check_dependencies()
        release = self.settings.value(PREFIX + 'manifest_url', DEFAULT_MANIFEST, type=str).strip()
        if release:
            self.github.request('release', release, self._handle_response)

    def check_catalog(self):
        """Haal toolmetadata op zonder plugins te downloaden."""
        url = self.settings.value(PREFIX + 'catalog_url', DEFAULT_CATALOG, type=str).strip()
        self.github.request('catalog', url, self._handle_response)

    def check_dependencies(self):
        """Haal centraal register op; cache enkel een gevalideerd resultaat."""
        return self.github.request('dependencies', DEFAULT_DEPENDENCIES_URL,
                                   self._handle_dependencies)

    def _handle_dependencies(self, kind, data, error):
        if error:
            self.notify('Afhankelijkheden niet vernieuwd: ' + error +
                        '. Laatst geldige lokale configuratie blijft beschikbaar.', Qgis.Warning)
            self._continue_dependency_install()
            return
        try:
            save_registry_cache(data)
            self.notify('GitHub-afhankelijkheden bijgewerkt.', Qgis.Success)
        except (ValueError, TypeError, OSError) as exc:
            self.notify('Afhankelijkheden ongeldig; cache behouden: ' + str(exc), Qgis.Warning)
        self._continue_dependency_install()

    def _continue_dependency_install(self):
        tool = self._pending_dependency_tool
        self._pending_dependency_tool = None
        if tool is not None:
            self._prepare_tool_install(tool)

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
        if self.batch_context or self._pending_dependency_tool:
            self.notify('Er wordt al een installatie voorbereid.', Qgis.Warning)
            return
        self._pending_dependency_tool = tool
        if not self.check_dependencies():
            self._pending_dependency_tool = None
            self.notify('Afhankelijkheden worden al opgehaald. Probeer straks opnieuw.', Qgis.Warning)

    def _prepare_tool_install(self, tool):
        """Gebruik het gevalideerde register na de GitHub-controle."""
        if self.batch_context:
            self.notify('Er wordt al een installatie voorbereid.', Qgis.Warning)
            return
        try:
            from .services.dependency_resolver import resolve
            from .services.installation_service import inspect_plugin
            registry = load_registry()
            from .services.batch_workflow import installed_plugin_versions
            actions = resolve(registry, tool['id'],
                              {'awv_common': installed_common_version()},
                              installed_plugins=installed_plugin_versions(registry))
            info = inspect_plugin(tool['id'])
            if info['symlink']:
                raise ValueError('Ontwikkelkoppelingen mogen niet bijgewerkt worden')
            if not actions:
                self.downloader.download(tool, self._download_finished)
                return
            library = actions[0]
            self.batch_context = {'plugin': tool, 'library': library, 'downloads': {}}
            self.notify('AWV Common is vereist. Eerst Common downloaden, daarna de plugin.', Qgis.Info)
            self.downloader.download(library, self._batch_library_finished)
        except Exception as exc:
            self.notify('Installatieplan mislukt: ' + str(exc), Qgis.Warning)

    def _batch_library_finished(self, tool_id, path, error):
        ctx = self.batch_context
        if not ctx:
            return
        if error:
            self.batch_context = None
            self.notify('Common-download mislukt: ' + error, Qgis.Warning)
            return
        ctx['downloads']['awv_common'] = path
        self.downloader.download(ctx['plugin'], self._batch_plugin_finished)

    def _batch_plugin_finished(self, tool_id, path, error):
        ctx = self.batch_context
        if not ctx:
            return
        try:
            if error:
                raise ValueError(error)
            ctx['downloads'][tool_id] = path
            job = prepare_batch_job(ctx['library'], ctx['plugin'], ctx['downloads'])
            self.pending_update = schedule_after_exit(job)
            self.notify('Common en plugin voorbereid. Sluit QGIS volledig af.', Qgis.Success)
        except Exception as exc:
            self.notify('Gecombineerde installatie mislukt: ' + str(exc), Qgis.Warning)
        finally:
            for item in ctx['downloads'].values():
                Path(item).unlink(missing_ok=True)
            self.batch_context = None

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
