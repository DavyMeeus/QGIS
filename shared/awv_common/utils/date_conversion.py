# =============================================================================
# AWV COMMON - DATUMCONVERSIES
# =============================================================================
#
# BESTAND:
#   date_conversion.py
#
# DOEL:
#   Datumwaarden uit verschillende bronnen omzetten
#   naar standaard Python-datums.
#
# GEBRUIK:
#   Kan door verschillende AWV-plugins worden gebruikt.
#
# FUNCTIES:
#   as_date()
#       Zet een waarde om naar een Python date.
#
#   as_datetime()
#       Zet een waarde om naar een Python datetime.
#
# =============================================================================


# =============================================================================
# 1. IMPORTS
# =============================================================================

from datetime import date, datetime, time


# =============================================================================
# 2. OMZETTEN NAAR DATUM
# =============================================================================

def as_date(value):

    """
    Zet een waarde om naar een Python-datum.

    Ondersteunde waarden:
    - Python datetime
    - Python date
    - QDate
    - QDateTime
    - Tekst YYYY-MM-DD
    - Tekst DD/MM/YYYY

    Geeft None terug wanneer omzetting niet mogelijk is.
    """

    # Lege waarde.
    if value is None:
        return None

    # Python datetime.
    if isinstance(value, datetime):
        return value.date()

    # Python date.
    if isinstance(value, date):
        return value

    # QDate.
    if hasattr(value, 'toPyDate'):
        return value.toPyDate()

    # QDateTime.
    if hasattr(value, 'toPyDateTime'):

        converted = value.toPyDateTime()

        return (
            converted.date()
            if converted
            else None
        )

    # Tekstwaarden.
    if isinstance(value, str):

        for fmt in (
            '%Y-%m-%d',
            '%d/%m/%Y'
        ):

            try:

                return datetime.strptime(
                    value.strip()[:10],
                    fmt
                ).date()

            except ValueError:
                continue

    return None


# =============================================================================
# 3. OMZETTEN NAAR DATUM EN TIJD
# =============================================================================

def as_datetime(value):

    """
    Zet een waarde om naar een Python datetime.

    Geeft None terug bij lege of niet-herkende waarden.
    """

    # Lege waarde.
    if value is None:
        return None

    # Python datetime.
    if isinstance(value, datetime):
        return value

    # QDateTime.
    if hasattr(value, 'toPyDateTime'):
        return value.toPyDateTime()

    # Python date.
    if isinstance(value, date):

        return datetime.combine(
            value,
            time.min
        )

    # QDate.
    if hasattr(value, 'toPyDate'):

        converted = value.toPyDate()

        return (
            datetime.combine(converted, time.min)
            if converted
            else None
        )

    # Tekstwaarden.
    if isinstance(value, str):

        formats = (
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%d',
            '%d/%m/%Y %H:%M:%S',
            '%d/%m/%Y'
        )

        for fmt in formats:

            try:

                return datetime.strptime(
                    value.strip(),
                    fmt
                )

            except ValueError:
                continue

    return None


# =============================================================================
# EINDE SCRIPT
# =============================================================================