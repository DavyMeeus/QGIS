"""Voorbereiding van een veilige update, zonder actieve QGIS-plugin te vervangen.

Na download + SHA-256-controle wordt een installatieopdracht bewaard buiten
het QGIS-pluginpad. De gebruiker voert de update pas na afsluiten van QGIS uit.
"""
import json
import shutil
from pathlib import Path
from qgis.core import QgsApplication
from .dependency_service import check_tool_dependencies
from .installation_service import inspect_plugin
from .package_service import validate_plugin_zip


def prepare_update(tool, downloaded_zip):
    """Bewaar gevalideerd ZIP en opdracht in het actieve QGIS-profiel."""
    if tool.get('type') != 'plugin':
        raise ValueError('Alleen QGIS-plugins worden ondersteund')
    dependencies = check_tool_dependencies(tool)
    if not dependencies['ready']:
        raise ValueError('Afhankelijkheden ontbreken: ' + str(dependencies['details']))
    info = inspect_plugin(tool['id'])
    if info['symlink']:
        raise ValueError('Ontwikkelkoppelingen mogen niet bijgewerkt worden')
    validate_plugin_zip(downloaded_zip, tool['id'], tool['sha256'])
    profile = Path(QgsApplication.qgisSettingsDirPath())
    staging = profile / 'awv_pending_updates' / tool['id']
    staging.mkdir(parents=True, exist_ok=True)
    archive = staging / 'release.zip'
    shutil.copyfile(downloaded_zip, archive)
    command = {
        'plugin_id': tool['id'],
        'version': tool['version'],
        'sha256': tool['sha256'],
        'zip_path': str(archive),
        'plugin_root': str(profile / 'python' / 'plugins'),
        'backup_root': str(profile / 'awv_plugin_backups'),
    }
    job = staging / 'update.json'
    temporary = staging / 'update.json.tmp'
    temporary.write_text(json.dumps(command, indent=2), encoding='utf-8')
    temporary.replace(job)
    return job
