# QGIS-toolbar voor AWV'ers

## Plugins

###- Fietspaden Trimble Geo7X verwerken

- [x] Plugin operatief

Fietspaden die opgemeten geweest zijn met een Trimble Geo7X kunnen met dit script geëxporteerd worden naar een csv om op te laden in WRApp.

### Topologische controle op feature layers

- [x] Plugin operatief

Deze plugin controleert de geometrische data op topologische fouten en geeft aan waar er aanpassingen dienen te gebeuren.

### Exporteer assetdata naar GeoJSON

- [x] *Plugin onder constructie*

Deze plugin zal data die opgeslagen is in een geopackage en de dotnotatie heeft, overeenkomstig met het OTL, wegschrijven als GeoJSON, met een e-wkt (crs 3812 of 31370).

### Exporteer een DAVIE aanvraag naar .gpkg

- [x] *Plugin onder constructie*

Deze plugin zal aangevraagde data van een GeoJSON wegschrijven naar een geopackage. Elke unieke typeURI zal weggeschreven worden naar een aparte feature layer in de geopackage. Ook wordt er rekening gehouden met de geometrie van de features. Er wordt onderscheid gemaakt tussen objecten als punt, lijn, polygoon of zonder geometrie.

### Genereer een .gpkg op basis van een OTL-subset

- [ ] *Plugin onder constructie*

Deze plugin zorgt ervoor dat je op basis van een aangemaakte OTL-subset en het geometrie-artefact een .gpkg aanmaakt met alle assettypes als aparte feature layer, opgesplitst per mogelijke geometrie. Alle aanwezige velden in de subset worden aangemaakt met een dotnotatie zodat een export van deze data eenvoudig kan verlopen.

### Geometrie kopiëren en toekennen aan een andere feature

- [ ] *Plugin onder constructie*

Deze plugin zorgt ervoor dat je de geometrie van een lijn- of polygoonsegment kan kopiëren en toekennen aan een andere feature met hetzelfde geometrietype.

---

## Scripts

Nog geen losse scripts beschikbaar :(



