def classFactory(iface):
    from .plugin import GeoJsonToGpkgPlugin
    return GeoJsonToGpkgPlugin(iface)