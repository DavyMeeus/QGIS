"""Asynchrone HTTPS-verzoeken via de QGIS-netwerkbeheerder.

De QGIS event loop blijft responsief. De caller krijgt het JSON-object
via callback(kind, data, error). Er worden geen tokens in URLs aanvaard.
"""
import json
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest
from qgis.core import QgsNetworkAccessManager
from awv_toolbox_manager.utils.version_utils import valid_url


class GitHubService:
    """Beheer gelijktijdige catalogus- en releaseverzoeken apart."""
    def __init__(self):
        self.network = QgsNetworkAccessManager.instance()
        self.replies = {}

    def request(self, kind, url, callback):
        """Start een verzoek; return False als dit type al bezig is."""
        if not valid_url(url):
            callback(kind, None, 'Ongeldige HTTPS-URL zonder tokens vereist')
            return False
        if kind in self.replies:
            return False
        req = QNetworkRequest(QUrl(url))
        req.setRawHeader(b'Accept', b'application/json')
        reply = self.network.get(req)
        self.replies[kind] = reply
        reply.finished.connect(lambda: self._finished(kind, reply, callback))
        return True

    def _finished(self, kind, reply, callback):
        """Rapporteer HTTP- en Qt-fouten en ruim het netwerkantwoord op."""
        self.replies.pop(kind, None)
        try:
            code = reply.error().value
            status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            if code != 0 or (status is not None and int(status) >= 400):
                callback(kind, None, f'HTTP={status}, Qt={code}, {reply.errorString()}')
                return
            data = json.loads(bytes(reply.readAll()).decode('utf-8'))
            if not isinstance(data, dict):
                raise ValueError('JSON-hoofdobject moet een object zijn')
            callback(kind, data, None)
        except (ValueError, TypeError, UnicodeError) as exc:
            callback(kind, None, 'Ongeldig JSON-antwoord: ' + str(exc))
        finally:
            reply.deleteLater()

    def stop(self):
        """Breek verzoeken af wanneer de plugin wordt uitgeschakeld."""
        for reply in list(self.replies.values()):
            reply.abort()
        self.replies.clear()
