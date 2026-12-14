"""QGIS entry point for AWV Toolbox Manager."""

def classFactory(iface):
    from .plugin import AWVToolboxManager
    return AWVToolboxManager(iface)
