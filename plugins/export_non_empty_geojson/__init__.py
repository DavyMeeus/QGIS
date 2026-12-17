def classFactory(iface):
    from .export_non_empty_geojson import ExportNonEmptyGeoJsonPlugin
    return ExportNonEmptyGeoJsonPlugin(iface)