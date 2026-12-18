# Export Non Empty GeoJSON 2.2.0

- Exporteert niet-lege attributen en XYZ-geometrie in Lambert 72 of Lambert 2008.
- **Enige inhoudelijke controle:** volgende velden moet bestaan, ingevuld en uniek zijn.
  - assetId.identificator
- **Enige inhoudelijke controle:** volgende velden moet bestaan, ingevuld maar moeten niet uniek zijn.
  - assetId.toegekendDoor
  - isActief
  - toestand
  - typeURI
  - datumOprichtingObject
- Andere velden zijn optioneel; ze kunnen worden geselecteerd.
- Geen topologische controles meer
- Technische controles op CRS, lege/niet-serialiseerbare geometrie en coördinaten blijven noodzakelijk om een bestand te kunnen schrijven.
- Gebogen geometrieën worden nog gesegmenteerd met 0,01 m tolerantie.
