# =============================================================================
# AWV - FIETSPADEN TRIMBLE GEO 7X
# =============================================================================
#
# BESTAND:
#   plugin.py
#
# DOEL:
#   Integratie van de fietspadenverwerking in QGIS.
#
# VERANTWOORDELIJKHEDEN:
#   1. Gedeelde AWV-bibliotheek beschikbaar maken.
#   2. Processing-provider registreren.
#   3. Knop toevoegen aan de QGIS-werkbalk.
#   4. Menu-item toevoegen.
#   5. Processing-algoritme openen.
#   6. Pluginonderdelen verwijderen bij uitschakeling.
#
# BELANGRIJK:
#   Dit bestand verwerkt zelf geen fietspadgegevens.
#   De eigenlijke verwerking gebeurt in algorithm.py.
#
# =============================================================================


# =============================================================================
# 1. IMPORTS
# =============================================================================

import sys

from pathlib import Path

from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from qgis.core import QgsApplication

from .services.installation_service import display_status


# =============================================================================
# 2. GEDEELDE AWV-BIBLIOTHEEK BESCHIKBAAR MAKEN
# =============================================================================

# De gedeelde functies bevinden zich in:
#
# QGIS_Git/shared/awv_common/
#
# Vanuit deze plugin gaan we twee mapniveaus omhoog:
#
# fietspaden_trimble_geo7x -> plugins -> QGIS_Git
#
# Vervolgens verwijzen we naar de map shared.

_SHARED = Path(__file__).resolve().parents[2] / 'shared'

# Voeg shared toe aan het Python-zoekpad wanneer de map bestaat.
#
# Hierdoor kunnen scripts functies importeren via:
#
# from awv_common... import ...

if _SHARED.is_dir() and str(_SHARED) not in sys.path:

    sys.path.insert(
        0,
        str(_SHARED)
    )


# =============================================================================
# 3. PROCESSING-PROVIDER IMPORTEREN
# =============================================================================

# De provider registreert het fietspadenalgoritme binnen QGIS.
#
# Deze import gebeurt na het instellen van het Python-zoekpad,
# omdat algorithm.py gebruikmaakt van awv_common.

from .provider import FietspadenProvider


# =============================================================================
# 4. HOOFDKLASSE VAN DE PLUGIN
# =============================================================================

class FietspadenPlugin:

    """
    Beheert de gebruikersinterface van de fietspadenplugin.

    De klasse zorgt voor:
    - Registratie van het algoritme.
    - Aanmaken van de werkbalkknop.
    - Aanmaken van het menu-item.
    - Openen van het algoritme.
    - Opruimen bij het uitschakelen.
    """

    # =========================================================================
    # 4.1 INITIALISATIE
    # =========================================================================

    def __init__(self, iface):

        """
        Wordt uitgevoerd wanneer QGIS de plugin aanmaakt.

        iface:
            Geeft toegang tot de gebruikersinterface van QGIS.
        """

        self.iface = iface

        # De actie wordt later aangemaakt.
        self.action = None

        # De Processing-provider wordt later geregistreerd.
        self.provider = None

    # =========================================================================
    # 4.2 PLUGIN TOEVOEGEN AAN QGIS
    # =========================================================================

    def initGui(self):

        """
        Wordt uitgevoerd wanneer de plugin wordt ingeschakeld.
        """

        # ---------------------------------------------------------------------
        # Processing-provider aanmaken en registreren
        # ---------------------------------------------------------------------

        self.provider = FietspadenProvider()

        QgsApplication.processingRegistry().addProvider(
            self.provider
        )

        # ---------------------------------------------------------------------
        # Pad naar het pictogram bepalen
        # ---------------------------------------------------------------------

        icon_path = Path(__file__).parent / 'icon.svg'

        # ---------------------------------------------------------------------
        # Actie aanmaken
        # ---------------------------------------------------------------------

        self.action = QAction(
            QIcon(str(icon_path)),
            'Fietspaden Trimble Geo 7X',
            self.iface.mainWindow()
        )

        # ---------------------------------------------------------------------
        # Klikactie koppelen aan run()
        # ---------------------------------------------------------------------

        self.action.triggered.connect(
            self.run
        )

        # ---------------------------------------------------------------------
        # Knop toevoegen aan de QGIS-werkbalk
        # ---------------------------------------------------------------------

        self.iface.addToolBarIcon(
            self.action
        )

        # ---------------------------------------------------------------------
        # Menu-item toevoegen
        # ---------------------------------------------------------------------

        self.iface.addPluginToMenu(
            'Fietspaden Trimble Geo 7X',
            self.action
        )

    # =========================================================================
    # 4.3 ALGORITME STARTEN
    # =========================================================================

    def run(self):

        """
        Opent het Processing-venster van de fietspadenverwerking.

        De gebruiker kan hier:
        - Een bronlaag selecteren.
        - Een GeoPackage-doellaag selecteren.
        - Een datumbereik instellen.
        - Een CSV-uitvoerbestand kiezen.
        """

        import processing

        # Identificatie:
        #
        # awv_fietspaden:
        #   ID van de Processing-provider.
        #
        # fietspaden_trimble_geo7x:
        #   ID van het algoritme.

        processing.execAlgorithmDialog(
            'awv_fietspaden:fietspaden_trimble_geo7x',
            {}
        )

    # =========================================================================
    # 4.4 PLUGIN UITSCHAKELEN
    # =========================================================================

    def unload(self):

        """
        Verwijdert de pluginonderdelen uit QGIS.
        """

        # ---------------------------------------------------------------------
        # Werkbalkknop en menu-item verwijderen
        # ---------------------------------------------------------------------

        if self.action:

            self.iface.removeToolBarIcon(
                self.action
            )

            self.iface.removePluginMenu(
                'Fietspaden Trimble Geo 7X',
                self.action
            )

            self.action = None

        # ---------------------------------------------------------------------
        # Processing-provider verwijderen
        # ---------------------------------------------------------------------

        if self.provider:

            QgsApplication.processingRegistry().removeProvider(
                self.provider
            )

            self.provider = None


# =============================================================================
# EINDE SCRIPT
# =============================================================================