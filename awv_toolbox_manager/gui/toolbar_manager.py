"""Centrale AWV-werkbalk voor reeds geladen QGIS-plugins.

De werkbalk maakt eigen proxy-acties en roept de originele QAction aan.
Daardoor blijven de plugins eigenaar van hun eigen actie en lifecycle.
Er wordt nooit een plugin geïmporteerd, geladen of geactiveerd door deze module.
"""
import json
from pathlib import Path
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QAction, QIcon
from qgis.utils import plugins

CONFIG = Path(__file__).resolve().parents[1] / 'config' / 'toolbar_order.json'


class AWVToolbarManager:
    """Synchroniseer de eigen werkbalk met de momenteel actieve plugins."""

    def __init__(self, iface, manager_action):
        self.iface = iface
        self.manager_action = manager_action
        self.toolbar = None
        self.timer = QTimer(iface.mainWindow())
        self.timer.setInterval(2500)
        self.timer.timeout.connect(self.refresh)
        self.proxies = {}
        self.signature = None

    def start(self):
        self.toolbar = self.iface.addToolBar('AWV Toolbox')
        self.toolbar.setObjectName('AWV_Centrale_Toolbar')
        self.refresh()
        self.timer.start()

    @staticmethod
    def _active_action(plugin_id):
        """Zoek de actie van een reeds actieve plugin zonder die te starten."""
        plugin = plugins.get(plugin_id)
        action = getattr(plugin, 'action', None) if plugin else None
        if isinstance(action, QAction) and not action.isSeparator():
            try:
                if not action.isEnabled() or not action.isVisible():
                    return None
            except RuntimeError:
                return None
            return action
        return None

    def refresh(self):
        """Herbouw alleen als de volgorde of actieve acties gewijzigd zijn."""
        if self.toolbar is None:
            return
        try:
            config = json.loads(CONFIG.read_text(encoding='utf-8'))
            order = config['toolbar_order']
            if not isinstance(order, list) or not all(isinstance(x, str) for x in order):
                raise ValueError('toolbar_order moet een lijst van plugin-IDs zijn')
        except (OSError, ValueError, KeyError, TypeError):
            return

        available = []
        for plugin_id in dict.fromkeys(order):
            original = self.manager_action if plugin_id == 'awv_toolbox_manager' else self._active_action(plugin_id)
            if original is not None:
                available.append((plugin_id, original))
        current = tuple((name, id(action)) for name, action in available)
        if current == self.signature:
            return
        self.signature = current
        self.toolbar.clear()
        self.proxies.clear()
        for plugin_id, original in available:
            proxy = QAction(original.icon(), original.text(), self.toolbar)
            proxy.setToolTip(original.toolTip() or original.text())
            proxy.setStatusTip(original.statusTip())
            # Herlees bij klikken de actieve plugin. Nooit een oude QAction
            # aanroepen nadat een plugin is uitgeschakeld of herladen.
            proxy.triggered.connect(lambda checked=False, pid=plugin_id: self.trigger(pid))
            self.toolbar.addAction(proxy)
            self.proxies[plugin_id] = proxy

    def trigger(self, plugin_id):
        original = self.manager_action if plugin_id == 'awv_toolbox_manager' else self._active_action(plugin_id)
        if original is not None:
            try:
                original.trigger()
            except RuntimeError:
                self.refresh()
        else:
            self.refresh()

    def stop(self):
        """Verwijder timer en uitsluitend de werkbalk van de Manager."""
        self.timer.stop()
        if self.toolbar is not None:
            self.toolbar.clear()
            self.iface.mainWindow().removeToolBar(self.toolbar)
            self.toolbar.deleteLater()
            self.toolbar = None
        self.proxies.clear()
        self.signature = None
