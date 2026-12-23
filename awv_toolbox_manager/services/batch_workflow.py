"""Maak een gecontroleerde batch-opdracht in het actieve QGIS-profiel."""
import ast
import json
import shutil
from pathlib import Path
from qgis.core import QgsApplication
from .common_install_service import validate_common_zip
from .package_service import validate_plugin_zip
from .dependency_resolver import validate_registry
from .installation_service import inspect_plugin

REGISTRY_URL = 'config/dependencies.json'


def load_registry():
    """Fase 2B gebruikt een lokaal, meegeleverd register; geen stilzwijgende fallback."""
    # Bij ontwikkeling ligt config naast awv_toolbox_manager.
    base = Path(__file__).resolve().parents[1]
    path = base / REGISTRY_URL
    if not path.is_file():
        raise ValueError('dependencies.json ontbreekt: ' + str(path))
    return validate_registry(json.loads(path.read_text(encoding='utf-8')))


def installed_common_version():
    path = Path(QgsApplication.qgisSettingsDirPath()) / 'python' / 'awv_common' / '__init__.py'
    if not path.is_file():
        return None
    from .common_install_service import _package_version
    return _package_version(path)


def installed_plugin_versions(registry):
    found = {}
    for name in registry['plugins']:
        info = inspect_plugin(name)
        if info['status'] == 'aanwezig':
            found[name] = info['version']
    return found


def prepare_batch_job(library, plugin, downloads):
    profile = Path(QgsApplication.qgisSettingsDirPath()).resolve()
    if inspect_plugin(plugin['id'])['symlink']:
        raise ValueError('Ontwikkelkoppeling wordt niet vervangen')
    common_target = profile / 'python' / 'awv_common'
    if common_target.is_symlink():
        raise ValueError('Common is een ontwikkelkoppeling')
    validate_common_zip(downloads['awv_common'], library['sha256'])
    validate_plugin_zip(downloads[plugin['id']], plugin['id'], plugin['sha256'])
    stage = profile / 'awv_pending_updates' / plugin['id']
    stage.mkdir(parents=True, exist_ok=True)
    components = []
    for item in (library, plugin):
        archive = stage / (item['id'] + '.zip')
        shutil.copyfile(downloads[item['id']], archive)
        components.append({'id': item['id'], 'type': item['type'],
                           'version': item['version'], 'sha256': item['sha256'],
                           'zip_path': str(archive)})
    job = stage / 'update.json'
    tmp = stage / 'update.json.tmp'
    tmp.write_text(json.dumps({'kind': 'batch', 'components': components,
                               'python_root': str(profile / 'python'),
                               'backup_root': str(profile / 'awv_plugin_backups')}, indent=2), encoding='utf-8')
    tmp.replace(job)
    return job
