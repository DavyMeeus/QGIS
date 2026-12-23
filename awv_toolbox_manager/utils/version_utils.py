"""Versievergelijking en validatie van openbare manifest-URLs."""
import re
from urllib.parse import urlparse

VERSION = '0.4.0'
PREFIX = 'awv_toolbox_manager/'
DEFAULT_MANIFEST = 'https://raw.githubusercontent.com/DavyMeeus/QGIS/main/config/releases.json'
DEFAULT_CATALOG = 'https://raw.githubusercontent.com/DavyMeeus/QGIS/main/config/tools.json'


def valid_url(url):
    """Accepteer uitsluitend HTTPS zonder credentials, query of fragment."""
    if not isinstance(url, str):
        return False
    parsed = urlparse(url)
    return bool(parsed.scheme == 'https' and parsed.netloc
                and not parsed.username and not parsed.password
                and not parsed.query and not parsed.fragment)


def version_tuple(value):
    """Zet X.Y.Z om naar (X,Y,Z); ongeldige versies geven ()."""
    if not isinstance(value, str) or not re.fullmatch(r'\d+\.\d+\.\d+', value):
        return ()
    return tuple(int(part) for part in value.split('.'))
