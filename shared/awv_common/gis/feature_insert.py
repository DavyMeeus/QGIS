# =============================================================================
# AWV COMMON - OBJECTEN TOEVOEGEN
# =============================================================================
#
# BESTAND:
#   feature_insert.py
#
# DOEL:
#   Nieuwe objecten toevoegen aan een bestaande QGIS-laag.
#
# FUNCTIONALITEIT:
#   - Objecten toevoegen.
#   - Resultaat controleren.
#   - Ruimtelijke grenzen bijwerken.
#   - Kaartweergave vernieuwen.
#   - Aantal toegevoegde objecten teruggeven.
#
# BELANGRIJK:
#   Deze functie schrijft rechtstreeks naar de gegevensprovider.
#
#   Er wordt geen volledige transactie uitgevoerd.
#   Bij een fout kunnen sommige objecten al opgeslagen zijn.
#
# =============================================================================


# =============================================================================
# 1. IMPORTS
# =============================================================================

from qgis.core import QgsProcessingException


# =============================================================================
# 2. OBJECTEN TOEVOEGEN
# =============================================================================

def add_features(
    target,
    features
):

    """
    Voegt objecten toe aan een bestaande QGIS-laag.

    Parameters:
    -----------
    target:
        Doellaag waaraan objecten toegevoegd worden.

    features:
        Lijst met nieuwe QgsFeature-objecten.

    Resultaat:
    ----------
    Aantal opgeslagen objecten.

    BELANGRIJK:
    Er wordt niet gecontroleerd op dubbele objecten.
    """

    # =========================================================================
    # 2.1 CONTROLEREN OF ER OBJECTEN ZIJN
    # =========================================================================

    if not features:

        return 0

    # =========================================================================
    # 2.2 OBJECTEN TOEVOEGEN
    # =========================================================================

    # Voeg de volledige lijst toe aan de gegevensprovider.

    ok, stored = target.dataProvider().addFeatures(
        features
    )

    # =========================================================================
    # 2.3 RESULTAAT CONTROLEREN
    # =========================================================================

    if not ok:

        raise QgsProcessingException(
            'Toevoegen mislukt; controleer rechten, '
            'veldtypes en geometrie. '
            'Mogelijk is een deel toegevoegd.'
        )

    # =========================================================================
    # 2.4 RUIMTELIJKE GRENZEN BIJWERKEN
    # =========================================================================

    target.updateExtents()

    # =========================================================================
    # 2.5 KAARTWEERGAVE VERNIEUWEN
    # =========================================================================

    target.triggerRepaint()

    # =========================================================================
    # 2.6 AANTAL TOEGEVOEGDE OBJECTEN TERUGGEVEN
    # =========================================================================

    return len(stored)


# =============================================================================
# EINDE SCRIPT
# =============================================================================