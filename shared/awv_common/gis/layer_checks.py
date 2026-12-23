# =============================================================================
# AWV COMMON - CONTROLE VAN QGIS-LAGEN
# =============================================================================
#
# BESTAND:
#   layer_checks.py
#
# PROJECT:
#   AWV Common
#
# DOEL:
#   Algemene controles uitvoeren op QGIS-lagen voordat
#   gegevens worden verwerkt of toegevoegd.
#
# WERKING:
#   1. Controleren of de bronlaag en doellaag beschikbaar zijn.
#   2. Controleren of beide lagen lijngeometrieën bevatten.
#   3. Controleren of de doellaag een GeoPackage is.
#   4. Controleren of alle verplichte doelvelden bestaan.
#   5. Controleren of de coördinatenstelsels geldig zijn.
#   6. Controleren of nieuwe objecten toegevoegd kunnen worden.
#
# GEBRUIK:
#   Deze module kan worden gebruikt door verschillende
#   QGIS-plugins en Processing-algoritmen van AWV.
#
# BELANGRIJK:
#   Dit script wijzigt geen gegevens.
#   Het voert uitsluitend controles uit.
#
#   Wanneer een controle mislukt, wordt een
#   QgsProcessingException gegenereerd.
#
# =============================================================================


# =============================================================================
# 1. IMPORTEREN VAN BENODIGDE QGIS-BIBLIOTHEKEN
# =============================================================================

from qgis.core import (

    # Wordt gebruikt om een Processing-algoritme
    # met een duidelijke foutmelding te stoppen.
    QgsProcessingException,

    # Bevat hulpmiddelen om het geometrische type
    # van een QGIS-laag te bepalen.
    QgsWkbTypes,

    # Bevat de mogelijkheden van een gegevensprovider.
    #
    # Hiermee kunnen we bijvoorbeeld controleren
    # of nieuwe objecten toegevoegd mogen worden.
    QgsVectorDataProvider

)


# =============================================================================
# 2. BRON- EN DOELLAAG CONTROLEREN
# =============================================================================

def validate_layers(
    source,
    target,
    required_fields
):

    """
    Controleert of de bronlaag en doellaag geschikt zijn
    voor het toevoegen van lijnobjecten.

    PARAMETERS
    ----------

    source:
        De bronlaag met de oorspronkelijke gegevens.

        Bijvoorbeeld:
        Een shapefile afkomstig van de Trimble Geo 7X.

    target:
        De bestaande GeoPackage-doellaag.

        Nieuwe objecten worden later door het
        Processing-algoritme aan deze laag toegevoegd.

    required_fields:
        Een lijst met verplichte veldnamen.

        Bijvoorbeeld:
        [
            'wegnummer',
            'typeFietspad',
            'breedte',
            'opnamedatum'
        ]

    RESULTAAT
    ---------

    Wanneer alle controles slagen:
        De functie eindigt zonder foutmelding.

    Wanneer een controle mislukt:
        De functie genereert een QgsProcessingException.

    BELANGRIJK
    ----------

    Deze functie:
    - Voegt geen objecten toe.
    - Verwijdert geen objecten.
    - Wijzigt geen attributen.
    - Wijzigt geen geometrieën.

    De functie controleert uitsluitend de invoergegevens.
    """

    # =========================================================================
    # 2.1 CONTROLEREN OF DE LAGEN BESCHIKBAAR ZIJN
    # =========================================================================

    # Controleer of de gebruiker een bronlaag
    # en een doellaag heeft geselecteerd.
    #
    # source is None:
    #   Er is geen geldige bronlaag beschikbaar.
    #
    # target is None:
    #   Er is geen doellaag beschikbaar.
    #
    # not target.isValid():
    #   QGIS beschouwt de doellaag als ongeldig.

    if (
        source is None
        or target is None
        or not target.isValid()
    ):

        raise QgsProcessingException(
            'Bronlaag of doellaag niet beschikbaar.'
        )

    # =========================================================================
    # 2.2 CONTROLEREN OF BEIDE LAGEN LIJNGEOMETRIEËN BEVATTEN
    # =========================================================================

    # De fietspadenverwerking verwacht lijnobjecten.
    #
    # QGIS ondersteunt verschillende geometrische types:
    #
    # - Punten
    # - Lijnen
    # - Polygonen
    #
    # QgsWkbTypes.geometryType() bepaalt het geometrische
    # hoofdtype van een laag.
    #
    # QgsWkbTypes.LineGeometry betekent dat het
    # geometrische type een lijn is.

    # -------------------------------------------------------------------------
    # Geometrietype van de bronlaag bepalen
    # -------------------------------------------------------------------------

    source_geometry_type = QgsWkbTypes.geometryType(
        source.wkbType()
    )

    # -------------------------------------------------------------------------
    # Geometrietype van de doellaag bepalen
    # -------------------------------------------------------------------------

    target_geometry_type = QgsWkbTypes.geometryType(
        target.wkbType()
    )

    # -------------------------------------------------------------------------
    # Controleren of beide lagen lijnlagen zijn
    # -------------------------------------------------------------------------

    if (
        source_geometry_type != QgsWkbTypes.LineGeometry
        or target_geometry_type != QgsWkbTypes.LineGeometry
    ):

        raise QgsProcessingException(
            'Beide lagen moeten lijnlagen zijn.'
        )

    # =========================================================================
    # 2.3 CONTROLEREN OF DE DOELLAAG EEN GEOPACKAGE IS
    # =========================================================================

    # De doellaag moet een bestaande GeoPackage-laag zijn.
    #
    # Een GeoPackage heeft doorgaans de extensie:
    #
    # .gpkg
    #
    # QGIS gebruikt de OGR-provider om GeoPackage-lagen
    # te lezen en te schrijven.
    #
    # Daarom controleren we:
    #
    # 1. Of de gegevensprovider 'ogr' is.
    # 2. Of '.gpkg' voorkomt in de bronverwijzing.
    #
    # Deze controle volgt de oorspronkelijke werkwijze.
    # Het is geen volledige controle van het bestandsformaat.

    # -------------------------------------------------------------------------
    # Provider van de doellaag ophalen
    # -------------------------------------------------------------------------

    provider_type = target.providerType()

    # -------------------------------------------------------------------------
    # Bronverwijzing van de doellaag ophalen
    # -------------------------------------------------------------------------

    target_source = target.source().lower()

    # -------------------------------------------------------------------------
    # GeoPackage controleren
    # -------------------------------------------------------------------------

    if (
        provider_type != 'ogr'
        or '.gpkg' not in target_source
    ):

        raise QgsProcessingException(
            'Selecteer een bestaande GeoPackage-laag als doel.'
        )

    # =========================================================================
    # 2.4 CONTROLEREN OF ALLE VERPLICHTE DOELVELDEN BESTAAN
    # =========================================================================

    # Het Processing-algoritme verwacht bepaalde
    # attributen in de GeoPackage.
    #
    # Voorbeelden:
    #
    # wegnummer
    # typeFietspad
    # breedte
    # opnamedatum
    #
    # Wanneer een verplicht veld ontbreekt,
    # kan het kopiëren van attributen mislukken.
    #
    # Daarom controleren we vooraf of alle
    # vereiste velden aanwezig zijn.

    # -------------------------------------------------------------------------
    # Lijst aanmaken voor ontbrekende velden
    # -------------------------------------------------------------------------

    missing = []

    # -------------------------------------------------------------------------
    # Alle verplichte velden controleren
    # -------------------------------------------------------------------------

    for field_name in required_fields:

        # Zoek het veld in de doellaag.
        #
        # indexOf() geeft:
        #
        # 0 of hoger:
        #   Het veld bestaat.
        #
        # -1:
        #   Het veld bestaat niet.

        field_index = target.fields().indexOf(
            field_name
        )

        # Voeg ontbrekende velden toe aan de lijst.

        if field_index < 0:

            missing.append(
                field_name
            )

    # -------------------------------------------------------------------------
    # Foutmelding bij ontbrekende velden
    # -------------------------------------------------------------------------

    if missing:

        raise QgsProcessingException(
            'Ontbrekende doelvelden: '
            + ', '.join(missing)
        )

    # =========================================================================
    # 2.5 CONTROLEREN OF DE COÖRDINATENSTELSELS GELDIG ZIJN
    # =========================================================================

    # CRS staat voor Coordinate Reference System.
    #
    # Een CRS bepaalt hoe geografische coördinaten
    # geïnterpreteerd moeten worden.
    #
    # Voorbeelden:
    #
    # EPSG:31370
    #   Belgian Lambert 72
    #
    # EPSG:3812
    #   Belgian Lambert 2008
    #
    # EPSG:4326
    #   WGS 84
    #
    # Wanneer bronlaag en doellaag verschillende
    # coördinatenstelsels gebruiken, kan QGIS
    # de geometrieën omzetten.
    #
    # Hiervoor moeten beide CRS-definities geldig zijn.

    # -------------------------------------------------------------------------
    # CRS van de bronlaag ophalen
    # -------------------------------------------------------------------------

    source_crs = source.sourceCrs()

    # -------------------------------------------------------------------------
    # CRS van de doellaag ophalen
    # -------------------------------------------------------------------------

    target_crs = target.crs()

    # -------------------------------------------------------------------------
    # Geldigheid controleren
    # -------------------------------------------------------------------------

    if (
        not source_crs.isValid()
        or not target_crs.isValid()
    ):

        raise QgsProcessingException(
            'Bron- en doel-CRS moeten geldig zijn.'
        )

    # =========================================================================
    # 2.6 CONTROLEREN OF DE DOELLAAG BESCHRIJFBAAR IS
    # =========================================================================

    # Niet elke QGIS-laag kan aangepast worden.
    #
    # Sommige lagen zijn bijvoorbeeld:
    #
    # - Alleen-lezen.
    # - Afkomstig van een gegevensbron zonder schrijfrechten.
    # - Niet geschikt om nieuwe objecten toe te voegen.
    #
    # Daarom controleren we of de gegevensprovider
    # de mogelijkheid AddFeatures ondersteunt.
    #
    # Deze controle geeft aan of de provider
    # objecten toevoegen ondersteunt.
    #
    # Ze garandeert niet dat het toevoegen ook
    # daadwerkelijk zal slagen.

    # -------------------------------------------------------------------------
    # Gegevensprovider ophalen
    # -------------------------------------------------------------------------

    provider = target.dataProvider()

    # -------------------------------------------------------------------------
    # Mogelijkheden van de provider ophalen
    # -------------------------------------------------------------------------

    capabilities = provider.capabilities()

    # -------------------------------------------------------------------------
    # Controleren of objecten toegevoegd kunnen worden
    # -------------------------------------------------------------------------

    can_add_features = bool(
        capabilities & QgsVectorDataProvider.AddFeatures
    )

    # -------------------------------------------------------------------------
    # Foutmelding wanneer toevoegen niet ondersteund wordt
    # -------------------------------------------------------------------------

    if not can_add_features:

        raise QgsProcessingException(
            'Doellaag is niet beschrijfbaar.'
        )

    # =========================================================================
    # 2.7 ALLE CONTROLES ZIJN GESLAAGD
    # =========================================================================

    # Wanneer de uitvoering dit punt bereikt,
    # zijn alle controles succesvol doorlopen.
    #
    # Er wordt geen expliciete waarde teruggegeven.
    #
    # Python geeft daardoor automatisch None terug.
    #
    # Het aanroepende algoritme kan vervolgens
    # verdergaan met de verwerking.


# =============================================================================
# EINDE SCRIPT
# =============================================================================