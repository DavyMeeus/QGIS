# AWV Topologiecontrole v0.3.4 - testversie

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

## Overlap geometrieën
- Controle op overlap tussen verhardingen en vegetatie
- Fout of waarschuwing indien er een bepaalde overlap, groter dan 0,01m2 gedetecteerd wordt

## Belangrijke beperkingen
- `isSimple()` signaleert een niet-simpele lijn maar levert niet altijd het
  exacte kruispunt. GEOS-validatiefouten van polygonen leveren waar mogelijk XY.
- Lege punten en dubbele MultiPoints zijn OGC-geldig; de AWV-controle kan
  strengere assetregels opleggen.
- Correcties aan polygonringen zijn bewust niet geautomatiseerd.
- Deze versie moet functioneel getest worden in QGIS 4.4 voordat publicatie.
- Het bestand `icon.svg` moet uit de bestaande werkende pluginmap worden
  meegenomen als het niet in deze ZIP aanwezig is.

## Vier uitbreidingen (v0.3.3 test)
1. Tijdelijke foutpuntenlaag in project-CRS met feature-ID, asset-ID, type, beschrijving en XY.
2. Zelfkruising, zelfaanraking en zelfoverlap van lijnsegmenten met XY-locaties. De segmentvergelijking is exact, zonder instelbare tolerantie; complexe curves worden overgeslagen.
3. Dubbele vertices worden als afzonderlijke meldingen geregistreerd; alleen aangrenzende duplicaten komen voor correctie in aanmerking.
4. Aangrenzende dubbele polygoonvertices kunnen op een kopie worden verwijderd, uitsluitend als de originele geometrie geldig is en type, geldigheid en oppervlakte behouden blijven.

Let op: fouten op een ongeldige polygoon worden niet automatisch gerepareerd.
De foutpuntenlaag is tijdelijk en verdwijnt zonder opslaan na het afsluiten van QGIS.
