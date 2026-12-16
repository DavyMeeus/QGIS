# =============================================================================
# AWV TOOLBOX MANAGER - DEPENDENCY SERVICE
# =============================================================================
# Doel: controleer afhankelijkheden zonder ze te installeren of te wijzigen.
# QGIS 4.x. Gebruik deze module vanuit de QGIS Python-omgeving.
#
# Let op: een geslaagde import bevestigt bereikbaarheid, niet de correcte
# werking van alle functies. Voor awv_common is nog geen formele versiebron
# afgesproken. Daarom wordt geen versienummer verzonnen.
# =============================================================================

import importlib
import importlib.util
from pathlib import Path


REQUIRED_FIETSPADEN_MODULES = (
    'awv_common.gis.crs_utils',
    'awv_common.gis.feature_insert',
    'awv_common.gis.field_mapping_helpers',
    'awv_common.gis.layer_checks',
    'awv_common.gis.line_endpoints',
    'awv_common.io.csv_export_helpers',
    'awv_common.utils.date_conversion',
)


def inspect_awv_common(check_modules=True):
    """Controleer awv_common in de actieve QGIS Python-omgeving.

    Parameters
    ----------
    check_modules : bool
        Importeer de zeven modules die de fietspadenplugin nodig heeft.
        Dit voert alleen module-initialisatie uit, geen QGIS-verwerking.

    Returns
    -------
    dict
        available: bool, location: str | None, missing: list[str],
        errors: dict[str, str], version: str | None.
    """
    result = {
        'available': False,
        'location': None,
        'missing': [],
        'errors': {},
        'version': None,
    }

    try:
        spec = importlib.util.find_spec('awv_common')
    except (ImportError, ValueError, AttributeError) as exc:
        result['errors']['awv_common'] = str(exc)
        return result

    if spec is None:
        result['missing'].append('awv_common')
        return result

    if spec.origin:
        result['location'] = str(Path(spec.origin))

    modules = REQUIRED_FIETSPADEN_MODULES if check_modules else ()
    for module_name in modules:
        try:
            importlib.import_module(module_name)
        except (ImportError, RuntimeError, AttributeError, ValueError) as exc:
            result['missing'].append(module_name)
            result['errors'][module_name] = f'{type(exc).__name__}: {exc}'

    # Een expliciet __version__ is optioneel. Ontbreekt het, dan is de
    # afhankelijkheid beschikbaar maar haar versie nog onbekend.
    try:
        common = importlib.import_module('awv_common')
        version = getattr(common, '__version__', None)
        if isinstance(version, str) and version.strip():
            result['version'] = version.strip()
    except (ImportError, RuntimeError, AttributeError) as exc:
        result['errors']['awv_common'] = f'{type(exc).__name__}: {exc}'
        result['missing'].append('awv_common')

    result['available'] = not result['missing']
    return result


def check_tool_dependencies(tool):
    """Controleer afhankelijkheden van een catalogustool.

    Voorlopig wordt de vereiste awv_common-controle expliciet toegepast op
    fietspaden_trimble_geo7x. Andere tools worden niet automatisch als
    afhankelijkheidsvrij beschouwd: hun regels moeten nog worden vastgelegd.
    """
    if not isinstance(tool, dict):
        raise TypeError('tool moet een dictionary zijn')

    if tool.get('id') == 'fietspaden_trimble_geo7x':
        info = inspect_awv_common(check_modules=True)
        return {
            'ready': info['available'],
            'dependency': 'awv_common',
            'details': info,
        }

    return {
        'ready': False,
        'dependency': None,
        'details': {'reason': 'Afhankelijkheden voor deze tool nog niet geconfigureerd'},
    }
