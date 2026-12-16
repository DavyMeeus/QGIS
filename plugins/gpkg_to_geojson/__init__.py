def classFactory(iface):
    from .plugin import GpkgToGeoJsonPlugin
    return GpkgToGeoJsonPlugin(iface)