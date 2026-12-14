# ============================================================
# AWV COMMON LIBRARY
# ============================================================
#
# BESTAND:
#   utils/dates.py
#
# DOEL:
#   Compatibiliteit behouden met scripts die datumfuncties
#   importeren vanuit awv_common.utils.dates.
#
# De eigenlijke datumverwerking bevindt zich in:
#   utils/date_conversion.py
#
# ============================================================

from .date_conversion import (
    as_date,
    as_datetime
)