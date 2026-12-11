def classFactory(iface):
    from .plugin import FietspadenPlugin
    return FietspadenPlugin(iface)
