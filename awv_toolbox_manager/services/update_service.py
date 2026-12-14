"""Vergelijk de versie van de Manager met het release-manifest.

Installatie van nieuwe releases is nog bewust niet geimplementeerd.
"""
from awv_toolbox_manager.utils.version_utils import VERSION, version_tuple


def describe_release(data):
    """Geef een statusbericht terug op basis van het release-manifest."""
    version = data.get('version')
    if not version_tuple(version):
        raise ValueError('Ongeldige managerversie')
    if version_tuple(version) > version_tuple(VERSION):
        return 'Nieuwe Manager-versie beschikbaar: ' + version, False
    return 'Manager is actueel (' + VERSION + ').', True
