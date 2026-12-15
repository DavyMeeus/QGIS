# ============================================================
# AWV TOOLBOX MANAGER
# ============================================================
#
# BESTAND:
#   services/installation_service.py
#
# VERSIE:
#   0.2.2
#
# QGIS:
#   4.0 en hoger
#
# DOEL:
#   Detecteren welke QGIS-plugins lokaal geïnstalleerd zijn.
#
# FUNCTIONALITEITEN:
#   1. Actieve QGIS-pluginmap bepalen.
#   2. Controleren of een plugin aanwezig is.
#   3. metadata.txt uitlezen.
#   4. Lokale pluginversie bepalen.
#   5. Symbolische koppelingen herkennen.
#   6. Lokale en externe versies vergelijken.
#   7. Installatiestatus teruggeven.
#
# BELANGRIJK:
#   Deze module voert uitsluitend controles uit.
#
#   Er worden GEEN plugins:
#   - geïnstalleerd;
#   - verwijderd;
#   - bijgewerkt;
#   - geactiveerd.
#
# ============================================================


# ============================================================
# 1. IMPORTS
# ============================================================

import re

from configparser import ConfigParser
from pathlib import Path

from qgis.core import QgsApplication

from ..utils.version_utils import version_tuple


# ============================================================
# 2. QGIS-PLUGINMAP BEPALEN
# ============================================================

def plugin_root():
    """
    Bepaalt de locatie van de plugins binnen het actieve
    QGIS-gebruikersprofiel.

    De locatie wordt opgevraagd via QgsApplication.

    Hierdoor hoeven we geen vaste macOS-, Windows- of
    Linux-paden te gebruiken.

    Returns
    -------
    Path
        Locatie van de QGIS-pluginmap.
    """

    return (
        Path(QgsApplication.qgisSettingsDirPath())
        / "python"
        / "plugins"
    )


# ============================================================
# 3. LOKALE PLUGIN CONTROLEREN
# ============================================================

def inspect_plugin(plugin_id):
    """
    Controleert of een QGIS-plugin lokaal aanwezig is.

    De functie controleert:

    1. Of de plugin-ID geldig is.
    2. Of de pluginmap bestaat.
    3. Of het een symbolische koppeling betreft.
    4. Of metadata.txt aanwezig is.
    5. Of een geldig versienummer beschikbaar is.

    De plugin wordt NIET geladen of uitgevoerd.

    Parameters
    ----------
    plugin_id : str
        Interne mapnaam van de plugin.

        Bijvoorbeeld:
            fietspaden_trimble_geo7x

    Returns
    -------
    dict
        Bevat:
        - status
        - version
        - symlink
        - path
    """

    # --------------------------------------------------------
    # 3.1 Plugin-ID controleren
    # --------------------------------------------------------

    if (
        not isinstance(plugin_id, str)
        or not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_]*",
            plugin_id
        )
    ):

        return {
            "status": "ongeldig_id",
            "version": None,
            "symlink": False,
            "path": ""
        }

    # --------------------------------------------------------
    # 3.2 Pluginlocatie bepalen
    # --------------------------------------------------------

    root = plugin_root()

    path = root / plugin_id

    # --------------------------------------------------------
    # 3.3 Controleren of de plugin bestaat
    # --------------------------------------------------------

    if not path.exists():

        return {
            "status": "ontbreekt",
            "version": None,
            "symlink": path.is_symlink(),
            "path": str(path)
        }

    # --------------------------------------------------------
    # 3.4 Symbolische koppeling herkennen
    # --------------------------------------------------------

    linked = path.is_symlink()

    # --------------------------------------------------------
    # 3.5 Controleren of het een map is
    # --------------------------------------------------------

    if not path.is_dir():

        return {
            "status": "ongeldige_map",
            "version": None,
            "symlink": linked,
            "path": str(path)
        }

    # --------------------------------------------------------
    # 3.6 metadata.txt zoeken
    # --------------------------------------------------------

    metadata = path / "metadata.txt"

    if not metadata.is_file():

        return {
            "status": "geen_metadata",
            "version": None,
            "symlink": linked,
            "path": str(path)
        }

    # --------------------------------------------------------
    # 3.7 Pluginversie uitlezen
    # --------------------------------------------------------

    parser = ConfigParser(
        interpolation=None
    )

    try:

        with metadata.open(
            encoding="utf-8-sig"
        ) as stream:

            parser.read_file(stream)

        version = parser.get(
            "general",
            "version"
        ).strip()

        # Controleer of het versienummer geldig is.
        if not version_tuple(version):

            raise ValueError(
                "Ongeldig versienummer"
            )

    except Exception:

        return {
            "status": "ongeldige_metadata",
            "version": None,
            "symlink": linked,
            "path": str(path)
        }

    # --------------------------------------------------------
    # 3.8 Resultaat teruggeven
    # --------------------------------------------------------

    return {
        "status": "aanwezig",
        "version": version,
        "symlink": linked,
        "path": str(path)
    }


# ============================================================
# 4. INSTALLATIESTATUS BEPALEN
# ============================================================

def display_status(tool):
    """
    Vergelijkt een plugin uit de GitHub-catalogus met de
    lokaal geïnstalleerde versie.

    Parameters
    ----------
    tool : dict
        Toolgegevens uit config/tools.json.

        Bijvoorbeeld:

        {
            "id": "fietspaden_trimble_geo7x",
            "name": "Fietspaden Trimble Geo7X",
            "type": "plugin",
            "version": "1.1.0"
        }

    Returns
    -------
    str
        Leesbare installatiestatus voor het beheerscherm.
    """

    # --------------------------------------------------------
    # 4.1 Type tool controleren
    # --------------------------------------------------------

    if tool["type"] != "plugin":

        return "Processing: detectie volgt"

    # --------------------------------------------------------
    # 4.2 Lokale plugin onderzoeken
    # --------------------------------------------------------

    info = inspect_plugin(
        tool["id"]
    )

    # --------------------------------------------------------
    # 4.3 Plugin ontbreekt of is ongeldig
    # --------------------------------------------------------

    if info["status"] != "aanwezig":

        if info["status"] == "ontbreekt":

            return "Niet geïnstalleerd"

        return (
            "Controle nodig: "
            + info["status"]
        )

    # --------------------------------------------------------
    # 4.4 Installatietype bepalen
    # --------------------------------------------------------

    if info["symlink"]:

        prefix = "Ontwikkelkoppeling"

    else:

        prefix = "Geïnstalleerd"

    # --------------------------------------------------------
    # 4.5 Versienummers vergelijken
    # --------------------------------------------------------

    local_version = version_tuple(
        info["version"]
    )

    remote_version = version_tuple(
        tool["version"]
    )

    # --------------------------------------------------------
    # 4.6 Update beschikbaar
    # --------------------------------------------------------

    if local_version < remote_version:

        return (
            f"{prefix}: update beschikbaar "
            f"({info['version']} → {tool['version']})"
        )

    # --------------------------------------------------------
    # 4.7 Lokale versie is nieuwer
    # --------------------------------------------------------

    if local_version > remote_version:

        return (
            f"{prefix}: lokaal nieuwer "
            f"({info['version']})"
        )

    # --------------------------------------------------------
    # 4.8 Versies zijn gelijk
    # --------------------------------------------------------

    return (
        f"{prefix}: actueel "
        f"({info['version']})"
    )


# ============================================================
# EINDE MODULE
# ============================================================