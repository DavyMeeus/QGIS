"""Alleen-lezen detectie van lokaal geinstalleerde QGIS-plugins.

Er worden geen plugins geactiveerd, verwijderd of overschreven.
Symbolische koppelingen worden expliciet als ontwikkelinstallatie gemarkeerd.
"""
from configparser import ConfigParser
from pathlib import Path
from qgis.core import QgsApplication
from ..utils.version_utils import version_tuple


def plugin_root():
    """Gebruik het actieve QGIS-profiel, niet een hardcoded macOS-pad."""
    return Path(QgsApplication.qgisSettingsDirPath()) / 'python' / 'plugins'


def inspect_plugin(plugin_id):
    """Lees metadata van een lokale plugin zonder deze te importeren.

    Resultaat bevat status, versie, pad en of het een symlink is.
    Een ontbrekende of ongeldige metadata.txt geeft een aparte status.
    """
    root = plugin_root()
    # Catalogus-IDs zijn gevalideerd; controleer ook hier voor veiligheid.
    import re
    if not isinstance(plugin_id, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', plugin_id):
        return {'status': 'ongeldig_id', 'version': None, 'symlink': False, 'path': ''}
    path = root / plugin_id
    if not path.exists():
        return {'status': 'ontbreekt', 'version': None, 'symlink': path.is_symlink(), 'path': str(path)}
    linked = path.is_symlink()
    if not path.is_dir():
        return {'status': 'ongeldige_map', 'version': None, 'symlink': linked, 'path': str(path)}
    metadata = path / 'metadata.txt'
    if not metadata.is_file():
        return {'status': 'geen_metadata', 'version': None, 'symlink': linked, 'path': str(path)}
    parser = ConfigParser(interpolation=None)
    try:
        with metadata.open(encoding='utf-8-sig') as stream:
            parser.read_file(stream)
        version = parser.get('general', 'version').strip()
        if not version_tuple(version):
            raise ValueError('ongeldige versie')
    except Exception:
        return {'status': 'ongeldige_metadata', 'version': None, 'symlink': linked, 'path': str(path)}
    return {'status': 'aanwezig', 'version': version, 'symlink': linked, 'path': str(path)}


def display_status(tool):
    """Vergelijk catalogusversie met lokale metadata, zonder wijzigingen."""
    if tool['type'] != 'plugin':
        return 'Processing: detectie volgt'
    info = inspect_plugin(tool['id'])
    if info['status'] != 'aanwezig':
        return 'Niet geinstalleerd' if info['status'] == 'ontbreekt' else 'Controle nodig: ' + info['status']
    prefix = 'Ontwikkelkoppeling' if info['symlink'] else 'Geinstalleerd'
    local, remote = version_tuple(info['version']), version_tuple(tool['version'])
    if local < remote:
        return f'{prefix}: update beschikbaar ({info["version"]} -> {tool["version"]})'
    if local > remote:
        return f'{prefix}: lokaal nieuwer ({info["version"]})'
    return f'{prefix}: actueel ({info["version"]})'
