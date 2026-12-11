# =============================================================================
# AWV - FIETSPADEN TRIMBLE GEO 7X
# =============================================================================
#
# BESTAND:
#   provider.py
#
# DOEL:
#   Registratie van het fietspadenalgoritme binnen QGIS Processing.
#
# BELANGRIJK:
#   Dit bestand bevat geen verwerking van fietspadgegevens.
#   Het maakt het algoritme beschikbaar binnen QGIS.
#
# =============================================================================


# =============================================================================
# 1. IMPORTS
# =============================================================================

from qgis.core import QgsProcessingProvider

# Importeer het algoritme uit algorithm.py.
from .algorithm import FietspadenAlgorithm


# =============================================================================
# 2. PROCESSING-PROVIDER
# =============================================================================

class FietspadenProvider(QgsProcessingProvider):

    """
    Processing-provider voor de AWV-fietspadenplugin.

    Deze provider bevat momenteel één algoritme:
        FietspadenAlgorithm
    """

    # =========================================================================
    # 2.1 UNIEKE IDENTIFICATIE
    # =========================================================================

    def id(self):

        """
        Geeft de interne identificatie van de provider terug.

        Deze identificatie wordt gebruikt in plugin.py.
        """

        return 'awv_fietspaden'

    # =========================================================================
    # 2.2 WEERGAVENAAM
    # =========================================================================

    def name(self):

        """
        Naam waaronder de provider zichtbaar wordt
        in de Processing Toolbox.
        """

        return 'AWV - fietspaden'

    # =========================================================================
    # 2.3 ALGORITMEN REGISTREREN
    # =========================================================================

    def loadAlgorithms(self):

        """
        Registreert de beschikbare algoritmen.

        QGIS roept deze functie aan wanneer
        de Processing-provider geladen wordt.
        """

        self.addAlgorithm(
            FietspadenAlgorithm()
        )


# =============================================================================
# EINDE SCRIPT
# =============================================================================