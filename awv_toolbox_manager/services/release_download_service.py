"""Download GitHub Release-ZIPs asynchroon en controleer ze voor installatie.

- Alleen openbare GitHub Releases in DavyMeeus/QGIS (voorlopige bron).
- Maximaal 100 MiB; streaming naar tijdelijke schijf, niet in geheugen.
- SHA-256 en veilige ZIP-structuur via package_service.
- Geen installatie of uitvoering van gedownloade code.
- Callback: callback(tool_id, zip_path_of_none, fout_of_none).
- De aanroeper is verantwoordelijk voor opruimen van een geslaagde download.
"""
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlparse
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest
from qgis.core import QgsNetworkAccessManager
from .package_service import validate_plugin_zip
from .common_install_service import validate_common_zip

MAX_BYTES = 100 * 1024 * 1024
RELEASE_PREFIX = 'https://github.com/DavyMeeus/QGIS/releases/download/'
ALLOWED_FINAL_HOSTS = {'github.com', 'objects.githubusercontent.com', 'release-assets.githubusercontent.com'}


class ReleaseDownloadService:
    """Een download per plugin-ID, zonder de QGIS-interface te blokkeren."""

    def __init__(self):
        self.manager = QgsNetworkAccessManager.instance()
        self.active = {}

    def download(self, tool, callback):
        """Start alleen bij een volledige, gecontroleerde catalogusvermelding."""
        tool_id = tool.get('id', '')
        url = tool.get('release_url', '')
        digest = tool.get('sha256', '')
        if not isinstance(tool_id, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', tool_id):
            callback(tool_id, None, 'Ongeldige plugin-ID')
            return
        if (tool.get('type') not in ('plugin', 'library') or not isinstance(url, str)
                or not url.startswith(RELEASE_PREFIX) or not url.endswith('.zip')
                or urlparse(url).query or urlparse(url).fragment
                or not isinstance(digest, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', digest)):
            callback(tool_id, None, 'Release-URL of SHA-256 ontbreekt/is ongeldig')
            return
        if tool_id in self.active:
            callback(tool_id, None, 'Download is al bezig')
            return
        fd, temp_path = tempfile.mkstemp(prefix='awv_release_', suffix='.zip')
        stream = os.fdopen(fd, 'wb')
        request = QNetworkRequest(QUrl(url))
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)
        request.setRawHeader(b'Accept', b'application/octet-stream')
        reply = self.manager.get(request)
        state = {'reply': reply, 'stream': stream, 'path': Path(temp_path),
                 'size': 0, 'failed': None, 'tool': tool, 'callback': callback}
        self.active[tool_id] = state
        reply.readyRead.connect(lambda: self._read(tool_id))
        reply.finished.connect(lambda: self._finish(tool_id))

    def _read(self, tool_id):
        state = self.active.get(tool_id)
        if state is None or state['failed']:
            return
        chunk = bytes(state['reply'].readAll())
        state['size'] += len(chunk)
        if state['size'] > MAX_BYTES:
            state['failed'] = 'Download groter dan 100 MiB'
            state['reply'].abort()
            return
        try:
            state['stream'].write(chunk)
        except OSError as exc:
            state['failed'] = 'Schrijffout: ' + str(exc)
            state['reply'].abort()

    def _finish(self, tool_id):
        state = self.active.get(tool_id)
        if state is None:
            return
        reply = state['reply']
        try:
            if not state['failed']:
                self._read(tool_id)
            state['stream'].close()
            status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            final_url = reply.url().toString()
            parsed = urlparse(final_url)
            if state['failed']:
                raise ValueError(state['failed'])
            if (reply.error().value != 0 or status != 200):
                raise ValueError(f'HTTP={status}, Qt={reply.error().value}: {reply.errorString()}')
            if parsed.scheme != 'https' or parsed.hostname not in ALLOWED_FINAL_HOSTS:
                raise ValueError('Download is omgeleid naar een niet-toegestane host')
            if state['size'] == 0:
                raise ValueError('Leeg installatiepakket')
            if state['tool']['type'] == 'library':
                validate_common_zip(state['path'], state['tool']['sha256'])
            else:
                validate_plugin_zip(state['path'], tool_id, state['tool']['sha256'])
            state['callback'](tool_id, str(state['path']), None)
        except Exception as exc:
            state['path'].unlink(missing_ok=True)
            state['callback'](tool_id, None, str(exc))
        finally:
            if not state['stream'].closed:
                state['stream'].close()
            reply.deleteLater()
            self.active.pop(tool_id, None)

    def stop(self):
        """Breek lopende downloads af bij uitschakelen van de Manager."""
        for state in list(self.active.values()):
            state['reply'].abort()
        # finished-signalen ruimen de tijdelijke bestanden op.
