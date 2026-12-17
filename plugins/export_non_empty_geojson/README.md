# Export Non Empty GeoJSON 2.2.0 (testversie)

- Exporteert niet-lege attributen en XYZ-geometrie in Lambert 72 of Lambert 2008.
- **Enige inhoudelijke controle:** `assetId.identificator` moet bestaan, ingevuld en uniek zijn.
- Andere velden zijn optioneel; ze kunnen worden geselecteerd.
- Geen topologische controles meer (dubbele XY-punten, polygonringen, multipart of ligging).
- Technische controles op CRS, lege/niet-serialiseerbare geometrie en coördinaten blijven noodzakelijk om een bestand te kunnen schrijven.
- Gebogen geometrieën worden nog gesegmenteerd met 0,01 m tolerantie.
- Test met kopieën voordat je deze versie voor DAVIE gebruikt.
