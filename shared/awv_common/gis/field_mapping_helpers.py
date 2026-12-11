# =============================================================================
# AWV COMMON - VELDMAPPING
# =============================================================================
#
# BESTAND:
#   field_mapping_helpers.py
#
# DOEL:
#   Attributen tussen verschillende gegevenslagen koppelen.
#
# FUNCTIONALITEIT:
#   - Bronvelden zoeken.
#   - Beschikbare veldkoppelingen bepalen.
#   - Ontbrekende bronvelden detecteren.
#   - Attributen kopiëren.
#   - Bepaalde tekstvelden omzetten naar hoofdletters.
#
# BELANGRIJK:
#   Dit script bevat geen specifieke AWV-veldnamen.
#
# =============================================================================


# =============================================================================
# 1. VELDKOPPELINGEN CONTROLEREN
# =============================================================================

def resolve_mapping(
    source_fields,
    field_map
):

    """
    Controleert welke bronvelden beschikbaar zijn.

    Parameters:
    -----------
    source_fields:
        Velden van de bronlaag.

    field_map:
        Gewenste veldkoppelingen.

    Resultaat:
    ----------
    mapped:
        Beschikbare veldkoppelingen.

    absent:
        Ontbrekende bronvelden.

    De vergelijking is niet hoofdlettergevoelig.
    """

    # =========================================================================
    # 1.1 BESCHIKBARE BRONVELDEN VERZAMELEN
    # =========================================================================

    # casefold() zorgt ervoor dat hoofdletters
    # en kleine letters gelijk behandeld worden.

    names = {
        field.name().casefold(): field.name()
        for field in source_fields
    }

    # =========================================================================
    # 1.2 BESCHIKBARE VELDKOPPELINGEN BEPALEN
    # =========================================================================

    mapped = [
        (
            names[src.casefold()],
            dst
        )
        for src, dst in field_map
        if src.casefold() in names
    ]

    # =========================================================================
    # 1.3 ONTBREKENDE BRONVELDEN BEPALEN
    # =========================================================================

    absent = [
        src
        for src, _ in field_map
        if src.casefold() not in names
    ]

    # =========================================================================
    # 1.4 RESULTATEN TERUGGEVEN
    # =========================================================================

    return mapped, absent


# =============================================================================
# 2. ATTRIBUTEN KOPIËREN
# =============================================================================

def copy_attributes(
    source_feature,
    target_feature,
    mapping,
    uppercase_fields=()
):

    """
    Kopieert attributen van een bronobject naar een doelobject.

    Parameters:
    -----------
    source_feature:
        Oorspronkelijk object.

    target_feature:
        Nieuw doelobject.

    mapping:
        Beschikbare veldkoppelingen.

    uppercase_fields:
        Doelvelden die naar hoofdletters moeten worden omgezet.

    Voorbeeld:
    ----------
    uppercase_fields=('wegnummer',)

    Hierdoor wordt bijvoorbeeld:
        n10 -> N10
    """

    # =========================================================================
    # 2.1 VELDKOPPELINGEN DOORLOPEN
    # =========================================================================

    for source_name, target_name in mapping:

        # Lees de waarde uit het bronobject.
        value = source_feature[source_name]

        # =====================================================================
        # 2.2 EVENTUEEL OMZETTEN NAAR HOOFDLETTERS
        # =====================================================================

        if (
            target_name in uppercase_fields
            and value is not None
            and not (
                hasattr(value, 'isNull')
                and value.isNull()
            )
        ):

            value = str(value).upper()

        # =====================================================================
        # 2.3 WAARDE TOEWIJZEN AAN DOELVELD
        # =====================================================================

        target_feature[target_name] = value


# =============================================================================
# EINDE SCRIPT
# =============================================================================