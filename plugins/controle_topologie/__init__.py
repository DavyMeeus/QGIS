def classFactory(iface):
    from .plugin import ControleTopologiePlugin
    return ControleTopologiePlugin(iface)