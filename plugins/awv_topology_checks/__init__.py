"""QGIS-entrypoint voor afzonderlijke topologische controles."""
def classFactory(iface):
    from .plugin import AWVTopologyChecks
    return AWVTopologyChecks(iface)
