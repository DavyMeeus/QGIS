# AWV Toolbox Manager 0.3.0: GitHub Releases-download

## Wat werkt
- Catalogus via GitHub `config/tools.json`.
- Installatiedetectie en versieverschillen.
- Downloadknop per plugin met `release_url` en `sha256`.
- QGIS-netwerkbeheer, HTTPS en gecontroleerde redirects.
- Download naar tijdelijke ZIP, limiet 100 MiB.
- SHA-256- en ZIP-controle zonder installatie.

## Vereiste velden in config/tools.json
Voeg bij `fietspaden_trimble_geo7x` deze twee velden toe nadat je de release daadwerkelijk gepubliceerd hebt:

```json
"release_url": "https://github.com/DavyMeeus/QGIS/releases/download/fietspaden-v1.1.0/fietspaden_trimble_geo7x.zip",
"sha256": "<64 hextekens van shasum -a 256 fietspaden_trimble_geo7x.zip>"
```

De URL hierboven is een voorbeeld voor een release die je zelf met exact deze tag en assetnaam moet aanmaken. De SHA-256 is een placeholder, geen echte hash. Vervang de placeholder door de werkelijke waarde en commit/push `config/tools.json`.

## Installatie
1. Maak een reservekopie van je huidige `QGIS_Git/awv_toolbox_manager`.
2. Vervang de volledige map door de inhoud van deze ZIP, inclusief submappen.
3. Herstart QGIS 4.4.
4. Open AWV Toolbox > Tools en vernieuw de catalogus.
5. Klik op ZIP downloaden en bevestig. Het resultaat verschijnt in de QGIS-meldingen.

## Beperkingen
- De knop installeert of activeert geen code.
- De download is uitsluitend voor publieke releases van DavyMeeus/QGIS; private GitHub-authenticatie is nog niet voorzien.
- Een succesvolle download blijft tijdelijk opgeslagen. Verwijder deze na de test of voeg later een beheerde downloadmap toe.
- Deze versie is syntactisch gecontroleerd, maar nog niet functioneel getest in QGIS 4.4.
- De hash in dezelfde GitHub-repository is geen onafhankelijke cryptografische handtekening. Beperk publicatierechten en bescherm releases.
