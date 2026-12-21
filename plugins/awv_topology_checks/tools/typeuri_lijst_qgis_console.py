# Plakken in de Python-console van QGIS met de polygoonlaag actief.
# Toont alle unieke typeURI's met hun korte naam, om overlap_rules.json in te vullen.
layer = iface.activeLayer()
uris = sorted({str(f['typeURI']) for f in layer.getFeatures() if f['typeURI']})
for uri in uris:
    print(uri.rsplit('#', 1)[-1], '  <-  ', uri)
