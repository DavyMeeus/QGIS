def classFactory(iface):
    from .plugin import TypeUriPlugin
    return TypeUriPlugin(iface)
