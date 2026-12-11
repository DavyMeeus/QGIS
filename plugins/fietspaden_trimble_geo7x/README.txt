QGIS 4.x - Fietspaden Trimble Geo 7X v2.1

Installeer ZIP via Plugins > Plugins beheren en installeren > Installeren vanuit ZIP.
Selecteer de shapefile als bron en een BESTAANDE GeoPackage-lijnlaag als doel.
De doelvelden moeten vooraf bestaan met exact deze namen:
wegnummer, typeFietspad, zijdeRijbaan, breedte, afstandRijbaan, typeTussenstrook, boordsteen, markering, wegverharding, kleur, verkeersbord, fietsrichting, notitie, opnamedatum

Veldmapping vanuit shapefile:
WEGNUMMER -> wegnummer
TYPEFIETSP -> typeFietspad
ZIJDERIJWE -> zijdeRijbaan
BREEDTE -> breedte
AFSTANDRIJ -> afstandRijbaan
TYPETSSSTR -> typeTussenstrook
BOORDSTEEN -> boordsteen
MARKERING -> markering
VERHARDING -> wegverharding
KLEUR -> kleur
VERKEERSBO -> verkeersbord
FIETSRICHT -> fietsrichting
NOTITIE -> notitie
OPNAMEDATU -> opnamedatum

De geometrie wordt getransformeerd naar het CRS van de GeoPackage-laag.
De CSV-export blijft beschikbaar met datumfilter en Lambert 72-coordinaten.
LET OP: objecten worden toegevoegd, niet overschreven. Maak eerst een reservekopie.
Niet getest in een draaiende QGIS 4-installatie.
