# TypeURI naar GeoPackage v1.1.0 (QGIS 4.x)

## Werking
- Leest een GeoJSON FeatureCollection en groepeert per `typeURI` en geometriefamilie.
- Splitst MultiPoint, MultiLineString en MultiPolygon naar **singleparts**: ieder onderdeel wordt een afzonderlijk GeoPackage-record met dezelfde attributen.
- Houdt Point, LineString en Polygon in afzonderlijke lagen.
- Behoudt originele attribuutnamen, inclusief **dotnotatie** zoals `assetId.identificator` en `assetId.toegekendDoor`. Alleen bij een conflict met gereserveerde namen (`gpkg_fid`, `geom`, `sqlite_*`) wordt hernoemd.
- `assetId.identificator` is verplicht, maar hoeft in deze importplugin niet uniek te zijn: meerdere singleparts kunnen dezelfde asset-ID dragen.
- `geojson_id` wordt niet overgenomen. GeoPackage gebruikt een eigen unieke `gpkg_fid`.
- Andere attributen worden als tekst opgeslagen; ontbrekende waarden blijven NULL.
- `geometry: null` krijgt een niet-ruimtelijke `_none`-tabel; lege Multi-geometrieën behouden een record met NULL-geometrie.
- Detecteert het bron-CRS en biedt optionele herprojectie. Zonder CRS-vermelding wordt EPSG:4326 aangenomen.
- Een bestaand doelbestand wordt na bevestiging volledig vervangen. Eerst wordt een tijdelijk bestand geschreven, zodat het bestaande bestand bij een fout behouden blijft.
- De uitvoerlagen worden na conversie in QGIS geladen.

## Installatie
Installeer de ZIP via QGIS > Plugins > Plugins beheren en installeren > Installeren vanuit ZIP.
De pluginmap moet `typeuri_geopackage` heten.

## Teststatus
Python-syntax en ZIP-structuur gecontroleerd; de GDAL/OGR-conversie moet nog functioneel getest worden in QGIS 4.4 met een echte GeoJSON, inclusief dotnotatie en MultiPolygon.
