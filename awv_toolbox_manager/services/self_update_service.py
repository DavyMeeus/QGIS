"""Valideer releases.json voor de eigen Manager-update.

Vereist een SHA-256 zodat de bestaande download- en offline-installatie-
controles niet worden omzeild. releases.json is geen onafhankelijke signatuur.
"""
import re
from urllib.parse import urlparse
from ..utils.version_utils import VERSION, version_tuple

PREFIX = 'https://github.com/DavyMeeus/QGIS/releases/download/'


def manifest_to_tool(data):
    version = data.get('version')
    url = data.get('download_url')
    sha = data.get('sha256')
    if not version_tuple(version) or version_tuple(version) <= version_tuple(VERSION):
        raise ValueError('Geen nieuwere Manager-versie')
    if not isinstance(url, str) or not url.startswith(PREFIX) or not url.endswith('.zip'):
        raise ValueError('Ongeldige GitHub Release-URL')
    parsed = urlparse(url)
    if parsed.query or parsed.fragment or parsed.username or parsed.password:
        raise ValueError('Release-URL bevat ongeldige onderdelen')
    if not isinstance(sha, str) or not re.fullmatch(r'[a-fA-F0-9]{64}', sha):
        raise ValueError('SHA-256 ontbreekt in releases.json (64 hextekens vereist)')
    return {
        'id': 'awv_toolbox_manager', 'name': 'AWV Toolbox Manager',
        'type': 'plugin', 'version': version, 'release_url': url,
        'sha256': sha,
    }
