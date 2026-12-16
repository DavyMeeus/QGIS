"""Valideer de externe toolcatalogus voordat deze in de GUI verschijnt.

De catalogus is uitsluitend metadata. Deze module installeert of voert
geen code van GitHub uit.
"""
import re
from urllib.parse import urlparse
from ..utils.version_utils import version_tuple


def parse_catalog(data):
    """Lees tools uit JSON en weiger ongeldige of dubbele identifiers."""
    if not isinstance(data, dict) or not isinstance(data.get('tools'), list):
        raise ValueError('tools moet een lijst zijn')
    tools, seen = [], set()
    for entry in data['tools']:
        if not isinstance(entry, dict):
            raise ValueError('Tool moet een object zijn')
        tool_id, name = entry.get('id'), entry.get('name')
        kind, version = entry.get('type'), entry.get('version')
        if (not isinstance(tool_id, str)
                or not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_]*', tool_id)
                or tool_id in seen or not isinstance(name, str) or not name.strip()
                or kind not in ('plugin', 'processing') or not version_tuple(version)):
            raise ValueError('Ongeldige of dubbele toolgegevens')
        seen.add(tool_id)
        # Optionele releasegegevens zijn vereist voor een actieve downloadknop.
        url = entry.get('release_url')
        sha = entry.get('sha256')
        if url is not None or sha is not None:
            if (not isinstance(url, str) or not url.startswith(
                    'https://github.com/DavyMeeus/QGIS/releases/download/')
                    or not url.endswith('.zip') or urlparse(url).query
                    or urlparse(url).fragment or not isinstance(sha, str)
                    or not re.fullmatch(r'[a-fA-F0-9]{64}', sha)):
                raise ValueError('Ongeldige release_url of sha256 voor ' + tool_id)
        tools.append({'id': tool_id, 'name': name, 'type': kind,
                      'version': version, 'release_url': url, 'sha256': sha})
    return tools
