# AWV Topologiecontrole v0.3.0 - testversie

## OGC/GEOS-validatie, gebaseerd op de aangeleverde JTS-lijst
- Controle op niet-eindige X/Y/Z-coördinaten.
- Controle op minimaal twee verschillende XY-posities per lijnonderdeel.
- GEOS-validatie voor ring-sluiting, self-intersection, holes buiten shell,
  geneste holes, disconnected interiors en ongeldige MultiPolygon-relaties.
- Fouten worden met beschikbare XY-coördinaten in het **laag-CRS** gelogd.
- JTS-foutcodes worden **niet** nagebootst: QGIS gebruikt GEOS.

## AWV-specifieke aanvullende controles behouden
- Dubbele XYZ-punten bij gelijke typeURI.
- Dubbele vertices, met uitzondering voor geldige gesloten lijnen.
- Zelfkruisende lijnen als waarschuwing (OGC laat dit toe).
- Overlappende lijnen bij gelijke typeURI.
- Dangles met uitzonderingspuntenlaag.
- Alleen veilig opeenvolgende lijnvertices verwijderen op een tijdelijke laag.

## Belangrijke beperkingen
- `isSimple()` signaleert een niet-simpele lijn maar levert niet altijd het
  exacte kruispunt. GEOS-validatiefouten van polygonen leveren waar mogelijk XY.
- Lege punten en dubbele MultiPoints zijn OGC-geldig; de AWV-controle kan
  strengere assetregels opleggen.
- Correcties aan polygonringen zijn bewust niet geautomatiseerd.
- Deze versie moet functioneel getest worden in QGIS 4.4 voordat publicatie.
- Het bestand `icon.svg` moet uit de bestaande werkende pluginmap worden
  meegenomen als het niet in deze ZIP aanwezig is.
