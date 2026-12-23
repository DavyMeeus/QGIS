# =============================================================================
# AWV COMMON - BEGIN- EN EINDCOORDINATEN
# =============================================================================
#
# BESTAND:
#   line_endpoints.py
#
# DOEL:
#   Begin- en eindcoördinaten van lijngeometrieën bepalen.
#
# ONDERSTEUNDE GEOMETRIEËN:
#   - Polyline
#   - MultiPolyline
#
# RESULTAAT:
#   vanX, vanY, totX, totY
#
# BELANGRIJK:
#   De geometrie moet vooraf in het gewenste
#   coördinatenstelsel staan.
#
# =============================================================================


# =============================================================================
# 1. BEGIN- EN EINDCOORDINATEN BEPALEN
# =============================================================================

def line_endpoint_coordinates(geometry):

    """
    Geeft de begin- en eindcoördinaten van een lijn terug.

    Resultaat:
    ----------
    (
        vanX,
        vanY,
        totX,
        totY
    )

    Wanneer geen bruikbare geometrie beschikbaar is,
    worden vier lege waarden teruggegeven.

    Bij een MultiPolyline worden het eerste punt van
    het eerste niet-lege onderdeel en het laatste punt
    van het laatste niet-lege onderdeel gebruikt.

    Deze punten vormen niet noodzakelijk de uiteinden
    van één aaneengesloten traject.
    """

    # =========================================================================
    # 1.1 STANDAARD LEGE WAARDEN
    # =========================================================================

    empty = (
        None,
        None,
        None,
        None
    )

    # =========================================================================
    # 1.2 GEOMETRIE CONTROLEREN
    # =========================================================================

    if (
        geometry.isNull()
        or geometry.isEmpty()
    ):

        return empty

    # =========================================================================
    # 1.3 MEERDELIGE LIJNEN VERWERKEN
    # =========================================================================

    if geometry.isMultipart():

        # Haal alle lijnonderdelen op.
        #
        # Lege onderdelen worden overgeslagen.

        parts = [
            part
            for part in geometry.asMultiPolyline()
            if part
        ]

        # Geen bruikbare onderdelen gevonden.
        if not parts:

            return empty

        # Eerste punt van het eerste onderdeel.
        first = parts[0][0]

        # Laatste punt van het laatste onderdeel.
        last = parts[-1][-1]

    # =========================================================================
    # 1.4 ENKELVOUDIGE LIJNEN VERWERKEN
    # =========================================================================

    else:

        # Haal alle punten van de lijn op.
        points = geometry.asPolyline()

        if not points:

            return empty

        # Eerste punt.
        first = points[0]

        # Laatste punt.
        last = points[-1]

    # =========================================================================
    # 1.5 COORDINATEN TERUGGEVEN
    # =========================================================================

    return (
        first.x(),
        first.y(),
        last.x(),
        last.y()
    )


# =============================================================================
# EINDE SCRIPT
# =============================================================================