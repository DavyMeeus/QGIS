# =============================================================================
# AWV COMMON - COORDINATENTRANSFORMATIES
# =============================================================================
#
# BESTAND:
#   crs_utils.py
#
# DOEL:
#   Algemene functies voor het omzetten tussen
#   verschillende coördinatenstelsels.
#
# CRS:
#   Coordinate Reference System.
#
# VOORBEELDEN:
#   EPSG:31370 = Belgian Lambert 72
#   EPSG:3812  = Belgian Lambert 2008
#   EPSG:4326  = WGS 84
#
# =============================================================================


# =============================================================================
# 1. IMPORTS
# =============================================================================

from qgis.core import (
    QgsCoordinateTransform,
    QgsProcessingException
)


# =============================================================================
# 2. COORDINATENTRANSFORMATIE AANMAKEN
# =============================================================================

def create_transform(
    source_crs,
    target_crs,
    context
):

    """
    Maakt een coördinatentransformatie aan.

    Parameters:
    -----------
    source_crs:
        Coördinatenstelsel van de brongegevens.

    target_crs:
        Gewenst coördinatenstelsel.

    context:
        QGIS Processing-context.

    Resultaat:
    ----------
    QgsCoordinateTransform:
        Wanneer omzetting nodig is.

    None:
        Wanneer bron en doel hetzelfde CRS gebruiken.
    """

    # -------------------------------------------------------------------------
    # Coördinatenstelsels controleren
    # -------------------------------------------------------------------------

    if (
        not source_crs.isValid()
        or not target_crs.isValid()
    ):

        raise QgsProcessingException(
            'Bron- en doel-CRS moeten geldig zijn.'
        )

    # -------------------------------------------------------------------------
    # Controleren of omzetting nodig is
    # -------------------------------------------------------------------------

    if source_crs == target_crs:

        return None

    # -------------------------------------------------------------------------
    # Transformatie aanmaken
    # -------------------------------------------------------------------------

    return QgsCoordinateTransform(
        source_crs,
        target_crs,
        context.transformContext()
    )


# =============================================================================
# EINDE SCRIPT
# =============================================================================