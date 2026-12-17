# AWV Topologiecontrole v0.2.0 - prototype

- Automatische herkenning van punt-, lijn- en polygoonlagen.
- Alle toepasselijke controles standaard aangevinkt.
- Alleen controleren wijzigt niets.
- Controleren en corrigeren maakt een **tijdelijke geheugenlaag**, geen wijziging aan de bron.
- Voor lijnen worden alleen opeenvolgende, identieke XYZ-vertices veilig verwijderd.
- Voor polygonen worden dubbele vertices voorlopig **alleen gemeld via geometrievalidatie**, niet automatisch verwijderd; ringsluitingen mogen niet verdwijnen.
- Self-intersections en overige GEOS-fouten worden gelogd met de door QGIS beschikbare XY-locatie.
- Punten met identieke XYZ en dezelfde typeURI worden gemeld, nooit automatisch verwijderd.
- Lijnen met dezelfde typeURI worden op overlap met positieve gemeenschappelijke lengte gecontroleerd.
- Dit is een prototype: functionele tests in QGIS 4.4 zijn vereist voordat het met echte AWV-assetdata gebruikt wordt.
- Tijdelijke lagen verdwijnen bij afsluiten tenzij je ze zelf opslaat.

## Installatie
Kopieer de volledige map `awv_topology_checks` naar `QGIS_Git/plugins/` en test via een symbolische koppeling in profiel AWV_Test, of installeer het ZIP via Plugins > Installeren vanuit ZIP.

## Dangles (v0.2.1)
Bij lijnlagen is de controle op vrije begin- en eindpunten standaard ingeschakeld. Een eindpunt geldt als aangesloten wanneer zijn XY exact op een andere lijn in dezelfde laag ligt. Een T-aansluiting telt mee; een kruising zonder eindpunt niet. Z wordt gelogd maar niet vergeleken. Er is geen tolerantie; kleine meetafwijkingen kunnen dus dangles opleveren. Gesloten lijnen worden overgeslagen. De controle wijzigt niets. Bij zeer grote lagen kan de vergelijking traag zijn.

## Toegestane dangles uitsluiten (v0.2.2)
- Maak in QGIS een puntenlaag met een punt op elk toegelaten vrij lijnuiteinde.
- Open de lijnlaag en start de topologiecontrole.
- Laat 'Toegestane dangles uitsluiten via puntenlaag' aangevinkt en kies de uitzonderingslaag in de keuzelijst.
- Alleen exact overeenkomende XY-locaties worden uitgesloten. CRS wordt naar het CRS van de lijnlaag omgezet. Z wordt niet vergeleken.
- Zonder geselecteerde uitzonderingslaag worden alle dangles gemeld.
- Zowel uitgesloten als gemelde dangles verschijnen in Logberichten > AWV Topologie, met coördinaten.
- De puntenlaag kan ook MultiPoint bevatten. De uitzonderingen worden niet opgeslagen in de plugin, maar blijven in je QGIS-project als aparte laag.

## Gesloten lijnonderdelen (v0.2.3)
Een lijn met identieke begin- en eindvertex (X, Y en Z exact gelijk) wordt niet als dubbele vertex gemeld als er minstens drie vertices tussen liggen. Dit geldt per onderdeel van een multipart-lijn. Andere dubbele vertices worden nog steeds gemeld. De sluitvertex wordt nooit automatisch verwijderd. Een gesloten lijn levert ook geen dangle op.
