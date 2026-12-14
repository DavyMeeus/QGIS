# =============================================================================
# AWV - FIETSPADEN TRIMBLE GEO 7X
# =============================================================================
#
# BESTAND:
#   algorithm.py
#
# DOEL:
#   Fietspadgegevens uit een Trimble Geo 7X verwerken.
#
# WERKING:
#   1. Bronlaag en GeoPackage-doellaag selecteren.
#   2. Invoergegevens controleren.
#   3. Bronvelden koppelen aan doelvelden.
#   4. Geometrieën omzetten naar het doel-CRS.
#   5. Fietspaden toevoegen aan de GeoPackage.
#   6. Fietspaden selecteren op opnamedatum.
#   7. Begin- en eindcoördinaten bepalen in Lambert 72.
#   8. CSV-bestand aanmaken.
#
# GEDEELDE FUNCTIES:
#   Algemene technische bewerkingen worden uitgevoerd
#   door modules uit awv_common.
#
# BELANGRIJK:
#   - Alle bronobjecten worden toegevoegd.
#   - Het datumfilter geldt alleen voor de CSV-export.
#   - Bestaande objecten worden niet verwijderd.
#   - Dubbele objecten worden niet automatisch voorkomen.
#   - Maak vooraf een reservekopie van de GeoPackage.
#
# =============================================================================


# =============================================================================
# 1. STANDAARD PYTHON-BIBLIOTHEKEN
# =============================================================================

from datetime import datetime


# =============================================================================
# 2. QGIS-BIBLIOTHEKEN
# =============================================================================

from qgis.PyQt.QtCore import QDate

from qgis.core import (
    QgsProcessingAlgorithm,
    QgsProcessing,
    QgsProcessingException,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterVectorLayer,
    QgsProcessingParameterDateTime,
    QgsProcessingParameterFileDestination,
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsGeometry
)


# =============================================================================
# 3. GEDEELDE AWV-FUNCTIES
# =============================================================================

# Datumconversies.
from awv_common.utils.date_conversion import (
    as_date,
    as_datetime
)

# CSV-bestanden schrijven.
from awv_common.io.csv_export_helpers import write_csv

# Coördinatentransformaties.
from awv_common.gis.crs_utils import create_transform

# Begin- en eindcoördinaten van lijnen bepalen.
from awv_common.gis.line_endpoints import line_endpoint_coordinates

# Bronvelden koppelen en attributen kopiëren.
from awv_common.gis.field_mapping_helpers import (
    resolve_mapping,
    copy_attributes
)

# QGIS-lagen controleren.
from awv_common.gis.layer_checks import validate_layers

# Objecten toevoegen aan gegevenslagen.
from awv_common.gis.feature_insert import add_features


# =============================================================================
# 4. DEFINITIE VAN HET ALGORITME
# =============================================================================

class FietspadenAlgorithm(QgsProcessingAlgorithm):

    """
    QGIS Processing-algoritme voor fietspaden.

    De algemene technische functies bevinden zich in awv_common.

    Dit bestand bevat de specifieke instellingen
    en verwerkingsvolgorde voor fietspaden.
    """

    # =========================================================================
    # 4.1 VELDKOPPELING
    # =========================================================================

    # Koppeling tussen bronvelden en doelvelden.
    #
    # Structuur:
    # ('bronveld', 'doelveld')

    FIELD_MAP = [
        ('WEGNUMMER', 'wegnummer'),
        ('TYPEFIETSP', 'typeFietspad'),
        ('ZIJDERIJWE', 'zijdeRijbaan'),
        ('BREEDTE', 'breedte'),
        ('AFSTANDRIJ', 'afstandRijbaan'),
        ('TYPETSSSTR', 'typeTussenstrook'),
        ('BOORDSTEEN', 'boordsteen'),
        ('MARKERING', 'markering'),
        ('VERHARDING', 'wegverharding'),
        ('KLEUR', 'kleur'),
        ('VERKEERSBO', 'verkeersbord'),
        ('FIETSRICHT', 'fietsrichting'),
        ('NOTITIE', 'notitie'),
        ('OPNAMEDATU', 'opnamedatum')
    ]

    # Vereiste velden in de GeoPackage.
    TARGET_FIELDS = [
        dst for _, dst in FIELD_MAP
    ]

    # Velden voor de CSV-export.
    #
    # Naast de attributen worden vier coördinaten toegevoegd.

    CSV_FIELDS = (
        [(dst, dst) for _, dst in FIELD_MAP]
        +
        [
            (name, name)
            for name in ('totX', 'totY', 'vanX', 'vanY')
        ]
    )

    # =========================================================================
    # 5. ALGEMENE ALGORITME-INFORMATIE
    # =========================================================================

    def name(self):
        return 'fietspaden_trimble_geo7x'

    def displayName(self):
        return 'Fietspaden verwerken - Trimble Geo 7X'

    def group(self):
        return 'AWV - fietspaden'

    def groupId(self):
        return 'awv_fietspaden'

    def createInstance(self):
        return FietspadenAlgorithm()

    def shortHelpString(self):

        return (
            'Voegt alle bronlijnen toe aan een bestaande '
            'GeoPackage-lijnlaag. '
            'WEGNUMMER wordt omgezet naar hoofdletters. '
            'De CSV bevat alle objecten uit de doellaag '
            'binnen de gekozen opnamedatums. '
            'Maak vooraf een reservekopie.'
        )

    # =========================================================================
    # 6. INVOERPARAMETERS
    # =========================================================================

    def initAlgorithm(self, config=None):

        """
        Definieert de invoervelden van het Processing-venster.
        """

        # ---------------------------------------------------------------------
        # Bronlaag
        # ---------------------------------------------------------------------

        self.addParameter(
            QgsProcessingParameterFeatureSource(
                'INPUT',
                'Bronlaag Trimble Geo 7X',
                [QgsProcessing.TypeVectorLine]
            )
        )

        # ---------------------------------------------------------------------
        # GeoPackage-doellaag
        # ---------------------------------------------------------------------

        self.addParameter(
            QgsProcessingParameterVectorLayer(
                'TARGET',
                'Doellaag GeoPackage (bestaande lijnlaag)',
                [QgsProcessing.TypeVectorLine]
            )
        )

        # ---------------------------------------------------------------------
        # Begindatum CSV-export
        # ---------------------------------------------------------------------

        self.addParameter(
            QgsProcessingParameterDateTime(
                'DATE_FROM',
                'Opnamedatum vanaf',
                QgsProcessingParameterDateTime.Date,
                defaultValue=QDate.currentDate()
            )
        )

        # ---------------------------------------------------------------------
        # Einddatum CSV-export
        # ---------------------------------------------------------------------

        self.addParameter(
            QgsProcessingParameterDateTime(
                'DATE_TO',
                'Opnamedatum tot en met',
                QgsProcessingParameterDateTime.Date,
                defaultValue=QDate.currentDate()
            )
        )

        # ---------------------------------------------------------------------
        # CSV-uitvoerbestand
        # ---------------------------------------------------------------------

        self.addParameter(
            QgsProcessingParameterFileDestination(
                'OUTPUT_CSV',
                'Uitvoer CSV',
                'CSV-bestand (*.csv)'
            )
        )

    # =========================================================================
    # 7. HOOFDVERWERKING
    # =========================================================================

    def processAlgorithm(self, parameters, context, feedback):

        """
        Voert de volledige fietspadenverwerking uit.
        """

        # =====================================================================
        # 7.1 INVOERPARAMETERS OPHALEN
        # =====================================================================

        source = self.parameterAsSource(
            parameters,
            'INPUT',
            context
        )

        target = self.parameterAsVectorLayer(
            parameters,
            'TARGET',
            context
        )

        output = self.parameterAsFileOutput(
            parameters,
            'OUTPUT_CSV',
            context
        )

        # Begindatum omzetten naar een Python-datum.
        start = as_date(
            self.parameterAsDateTime(
                parameters,
                'DATE_FROM',
                context
            )
        )

        # Einddatum omzetten naar een Python-datum.
        end = as_date(
            self.parameterAsDateTime(
                parameters,
                'DATE_TO',
                context
            )
        )

        # =====================================================================
        # 7.2 DATUMBEREIK CONTROLEREN
        # =====================================================================

        if not start or not end or start > end:

            raise QgsProcessingException(
                'Ongeldig datumbereik.'
            )

        # =====================================================================
        # 7.3 BRON- EN DOELLAAG CONTROLEREN
        # =====================================================================

        # De algemene controles worden uitgevoerd door awv_common.
        #
        # Er wordt onder andere gecontroleerd op:
        # - Beschikbaarheid van de lagen.
        # - Lijngeometrie.
        # - GeoPackage als doellaag.
        # - Vereiste doelvelden.
        # - Geldige coördinatenstelsels.
        # - Schrijfmogelijkheden.

        validate_layers(
            source,
            target,
            self.TARGET_FIELDS
        )

        # =====================================================================
        # 7.4 VELDKOPPELING VOORBEREIDEN
        # =====================================================================

        # Bepaal welke bronvelden beschikbaar zijn.
        #
        # De functie houdt geen rekening met het verschil
        # tussen hoofdletters en kleine letters.

        mapped, absent = resolve_mapping(
            source.fields(),
            self.FIELD_MAP
        )

        # Toon een waarschuwing bij ontbrekende bronvelden.

        if absent:

            feedback.pushWarning(
                'Ontbrekende bronvelden blijven leeg: '
                + ', '.join(absent)
            )

        # =====================================================================
        # 7.5 COORDINATENTRANSFORMATIE VOORBEREIDEN
        # =====================================================================

        # Maak alleen een transformatie wanneer het CRS
        # van de bronlaag verschilt van dat van de doellaag.

        transform = create_transform(
            source.sourceCrs(),
            target.crs(),
            context
        )

        # =====================================================================
        # 7.6 FIETSPADEN UIT DE BRONLAAG VERWERKEN
        # =====================================================================

        # Tijdelijke lijst met nieuwe objecten.
        features = []

        # Aantal bronobjecten.
        count = max(source.featureCount(), 1)

        # Doorloop alle bronobjecten.

        for i, feat in enumerate(source.getFeatures()):

            # Controleer of de gebruiker de verwerking annuleert.

            if feedback.isCanceled():

                raise QgsProcessingException(
                    'Verwerking geannuleerd voor toevoegen.'
                )

            # -----------------------------------------------------------------
            # Nieuw object aanmaken
            # -----------------------------------------------------------------

            new = QgsFeature(
                target.fields()
            )

            # -----------------------------------------------------------------
            # Geometrie overnemen
            # -----------------------------------------------------------------

            geom = QgsGeometry(
                feat.geometry()
            )

            if not geom.isNull():

                # Coördinaten omzetten indien nodig.
                if transform:
                    geom.transform(transform)

                # Geometrie toewijzen.
                new.setGeometry(geom)

            # -----------------------------------------------------------------
            # Attributen kopiëren
            # -----------------------------------------------------------------

            # De algemene functie kopieert de gekoppelde velden.
            #
            # Alleen het doelveld wegnummer wordt omgezet
            # naar hoofdletters.

            copy_attributes(
                source_feature=feat,
                target_feature=new,
                mapping=mapped,
                uppercase_fields=('wegnummer',)
            )

            # Voeg het nieuwe object toe aan de tijdelijke lijst.
            features.append(new)

            # Voortgang bijwerken.
            feedback.setProgress(
                int(45 * (i + 1) / count)
            )

        # =====================================================================
        # 7.7 OBJECTEN TOEVOEGEN AAN DE GEOPACKAGE
        # =====================================================================

        # De algemene schrijffunctie staat in awv_common.
        #
        # LET OP:
        # Bestaande objecten blijven behouden.
        # Er wordt niet gecontroleerd op dubbele objecten.

        added = add_features(
            target,
            features
        )

        feedback.pushInfo(
            f'{added} object(en) toegevoegd.'
        )

        # =====================================================================
        # 7.8 CSV-EXPORT VOORBEREIDEN
        # =====================================================================

        # De coördinaten in de CSV worden weergegeven
        # in Belgian Lambert 72 (EPSG:31370).

        lambert72 = QgsCoordinateReferenceSystem(
            'EPSG:31370'
        )

        to_lambert = create_transform(
            target.crs(),
            lambert72,
            context
        )

        # Tijdelijke lijst voor CSV-records.
        rows = []

        # =====================================================================
        # 7.9 DOELLAAG DOORLOPEN
        # =====================================================================

        # BELANGRIJK:
        #
        # De volledige doellaag wordt doorlopen.
        #
        # Dit betekent dat ook eerder opgeslagen fietspaden
        # in de CSV-export kunnen terechtkomen.

        for feat in target.getFeatures():

            # Controleer of de gebruiker annuleert.

            if feedback.isCanceled():

                raise QgsProcessingException(
                    'CSV-export geannuleerd; '
                    'toegevoegde objecten blijven behouden.'
                )

            # -----------------------------------------------------------------
            # Opnamedatum uitlezen
            # -----------------------------------------------------------------

            opname = as_datetime(
                feat['opnamedatum']
            )

            # -----------------------------------------------------------------
            # Datumfilter toepassen
            # -----------------------------------------------------------------

            # Objecten zonder geldige opnamedatum worden overgeslagen.
            #
            # Alleen objecten binnen het gekozen datumbereik
            # worden opgenomen.

            if (
                opname is None
                or not start <= opname.date() <= end
            ):

                continue

            # -----------------------------------------------------------------
            # Attributen verzamelen
            # -----------------------------------------------------------------

            row = {
                field: feat[field]
                for field, _ in self.CSV_FIELDS
                if field not in (
                    'vanX',
                    'vanY',
                    'totX',
                    'totY'
                )
            }

            # -----------------------------------------------------------------
            # Opnamedatum omzetten naar DD/MM/YYYY voor CSV-export
            # -----------------------------------------------------------------

            row['opnamedatum'] = opname.strftime('%d/%m/%Y')
            
            # =================================================================
            # 7.10 BEGIN- EN EINDCOORDINATEN BEPALEN
            # =================================================================

            geom = QgsGeometry(
                feat.geometry()
            )

            # Zet de geometrie om naar Lambert 72 indien nodig.

            if (
                not geom.isNull()
                and not geom.isEmpty()
                and to_lambert
            ):

                geom.transform(to_lambert)

            # Lees de begin- en eindcoördinaten.
            #
            # De algemene functie staat in:
            # awv_common/gis/line_endpoints.py

            van_x, van_y, tot_x, tot_y = (
                line_endpoint_coordinates(geom)
            )

            # Voeg de coördinaten toe aan het CSV-record.

            row.update({
                'vanX': van_x,
                'vanY': van_y,
                'totX': tot_x,
                'totY': tot_y
            })

            # Bewaar het record.
            rows.append(row)

        # =====================================================================
        # 7.11 CSV-RECORDS SORTEREN
        # =====================================================================

        # Sorteer volgens:
        # 1. Wegnummer
        # 2. Opnamedatum

        rows.sort(
            key=lambda row: (
                str(
                    row.get('wegnummer') or ''
                ).upper(),

                as_datetime(
                    row.get('opnamedatum')
                ) or datetime.min
            )
        )

        # =====================================================================
        # 7.12 CSV-BESTAND SCHRIJVEN
        # =====================================================================

        # De algemene CSV-functie zorgt voor:
        #
        # - UTF-8-codering met BOM.
        # - Puntkomma als scheidingsteken.
        # - Kolomnamen.
        # - Datumopmaak.
        # - Lege waarden.

        write_csv(
            output,
            rows,
            self.CSV_FIELDS
        )

        # =====================================================================
        # 7.13 VERWERKING AFRONDEN
        # =====================================================================

        feedback.setProgress(100)

        feedback.pushInfo(
            f'{len(rows)} records geëxporteerd.'
        )

        # Geef de resultaten terug aan QGIS.

        return {
            'OUTPUT_CSV': output,
            'ADDED_COUNT': added,
            'EXPORTED_COUNT': len(rows)
        }


# =============================================================================
# EINDE SCRIPT
# =============================================================================
