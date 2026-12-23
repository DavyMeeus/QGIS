# =============================================================================
# AWV COMMON - CSV EXPORT
# =============================================================================
#
# BESTAND:
#   csv_export_helpers.py
#
# DOEL:
#   CSV-bestanden op een uniforme manier aanmaken.
#
# FUNCTIONALITEIT:
#   - CSV-bestanden schrijven.
#   - Kolomnamen toevoegen.
#   - Datumwaarden formatteren.
#   - Lege waarden verwerken.
#   - UTF-8-codering gebruiken.
#   - Puntkomma als scheidingsteken ondersteunen.
#
# =============================================================================


# =============================================================================
# 1. IMPORTS
# =============================================================================

import csv

from datetime import date, datetime


# =============================================================================
# 2. WAARDEN VOORBEREIDEN VOOR CSV
# =============================================================================

def csv_value(value):

    """
    Zet een veldwaarde om naar een CSV-geschikte waarde.

    Regels:
    - None wordt lege tekst.
    - QGIS NULL-waarden worden lege tekst.
    - Datums krijgen een vaste notatie.
    - Andere waarden blijven behouden.
    """

    # -------------------------------------------------------------------------
    # Lege waarden controleren
    # -------------------------------------------------------------------------

    if (
        value is None
        or (
            hasattr(value, 'isNull')
            and value.isNull()
        )
    ):

        return ''

    # -------------------------------------------------------------------------
    # QGIS/PyQt-datumwaarden omzetten
    # -------------------------------------------------------------------------

    if hasattr(value, 'toPyDateTime'):

        value = value.toPyDateTime()

    elif hasattr(value, 'toPyDate'):

        value = value.toPyDate()

    # -------------------------------------------------------------------------
    # Datum en tijd formatteren
    # -------------------------------------------------------------------------

    if isinstance(value, datetime):

        return value.strftime(
            '%Y-%m-%d %H:%M:%S'
        )

    # -------------------------------------------------------------------------
    # Enkel datum formatteren
    # -------------------------------------------------------------------------

    if isinstance(value, date):

        return value.strftime(
            '%Y-%m-%d'
        )

    return value


# =============================================================================
# 3. CSV-BESTAND SCHRIJVEN
# =============================================================================

def write_csv(
    path,
    rows,
    fields,
    delimiter=';'
):

    """
    Schrijft records naar een CSV-bestand.

    Parameters:
    -----------
    path:
        Locatie van het uitvoerbestand.

    rows:
        Lijst met records.
        Elk record is een woordenboek.

    fields:
        Lijst met veldnamen en kolomnamen.

        Voorbeeld:
        [
            ('wegnummer', 'wegnummer'),
            ('breedte', 'breedte')
        ]

    delimiter:
        Scheidingsteken.
        Standaard wordt een puntkomma gebruikt.
    """

    # -------------------------------------------------------------------------
    # Uitvoerbestand openen
    # -------------------------------------------------------------------------

    # utf-8-sig:
    # UTF-8 met BOM, zodat Excel de codering gemakkelijker herkent.

    with open(
        path,
        'w',
        newline='',
        encoding='utf-8-sig'
    ) as handle:

        # ---------------------------------------------------------------------
        # CSV-schrijver aanmaken
        # ---------------------------------------------------------------------

        writer = csv.writer(
            handle,
            delimiter=delimiter
        )

        # ---------------------------------------------------------------------
        # Kolomnamen schrijven
        # ---------------------------------------------------------------------

        writer.writerow([
            alias
            for _, alias in fields
        ])

        # ---------------------------------------------------------------------
        # Records schrijven
        # ---------------------------------------------------------------------

        for row in rows:

            writer.writerow([
                csv_value(
                    row.get(field)
                )
                for field, _ in fields
            ])


# =============================================================================
# EINDE SCRIPT
# =============================================================================