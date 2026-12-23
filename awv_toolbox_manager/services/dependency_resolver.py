"""AWV v0.4.0 fase 1: maak een installatieplan, zonder bestanden te wijzigen.

De resolver werkt zonder QGIS-imports zodat tests buiten QGIS mogelijk zijn.
Een versievoorwaarde is een komma-gescheiden lijst van >=, >, <=, < of ==.
"""
import re
from urllib.parse import urlparse

VERSION = re.compile(r'\d+\.\d+\.\d+\Z')
SHA256 = re.compile(r'[0-9a-fA-F]{64}\Z')
ID = re.compile(r'[A-Za-z][A-Za-z0-9_]*\Z')
RELEASE_ROOT = 'https://github.com/DavyMeeus/QGIS/releases/download/'


def _version(value):
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        raise ValueError('Ongeldig versienummer: ' + repr(value))
    return tuple(map(int, value.split('.')))


def satisfies(version, expression):
    """Vergelijk een geïnstalleerde versie met expliciete versievoorwaarden."""
    current = _version(version)
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError('Lege versievoorwaarde')
    operators = {'>=': lambda a, b: a >= b, '<=': lambda a, b: a <= b,
                 '==': lambda a, b: a == b, '>': lambda a, b: a > b,
                 '<': lambda a, b: a < b}
    for clause in expression.split(','):
        match = re.fullmatch(r'\s*(>=|<=|==|>|<)\s*(\d+\.\d+\.\d+)\s*', clause)
        if not match:
            raise ValueError('Ongeldige versievoorwaarde: ' + repr(clause))
        if not operators[match.group(1)](current, _version(match.group(2))):
            return False
    return True


def validate_registry(registry):
    """Valideer het volledige register; geen onbekende plugins toelaten."""
    if not isinstance(registry, dict) or registry.get('schema_version') != 1:
        raise ValueError('Ongeldige schema_version (verwacht 1)')
    libraries, plugins = registry.get('libraries'), registry.get('plugins')
    if not isinstance(libraries, dict) or not isinstance(plugins, dict):
        raise ValueError('libraries en plugins moeten objecten zijn')
    for name, item in libraries.items():
        if not ID.fullmatch(name) or not isinstance(item, dict):
            raise ValueError('Ongeldige bibliotheek')
        _version(item.get('version'))
        url, digest = item.get('release_url'), item.get('sha256')
        if not isinstance(url, str) or not url.startswith(RELEASE_ROOT) or not url.endswith('.zip'):
            raise ValueError('Ongeldige release-URL voor ' + name)
        parsed = urlparse(url)
        if parsed.query or parsed.fragment or parsed.username or parsed.password:
            raise ValueError('Ongeldige release-URL-parameters')
        if not isinstance(digest, str) or not SHA256.fullmatch(digest):
            raise ValueError('SHA-256 ontbreekt voor ' + name)
    for name, item in plugins.items():
        if not ID.fullmatch(name) or not isinstance(item, dict) or not isinstance(item.get('requires'), dict):
            raise ValueError('Ongeldige pluginconfiguratie')
        for dependency, constraint in item['requires'].items():
            if dependency not in libraries:
                raise ValueError('Onbekende afhankelijkheid: ' + dependency)
            satisfies(libraries[dependency]['version'], constraint)
    return registry


def resolve(registry, plugin_id, installed_libraries, *, installed_plugins=None):
    """Plan enkel benodigde bibliotheekinstallaties; blokkeer incompatibiliteit.

    installed_libraries: mapping naam -> versie of None.
    installed_plugins: mapping plugin-id -> versie, voor compatibiliteitscontrole.
    Geeft alleen library-acties terug; de plugin zelf wordt door de bestaande
    installatieworkflow toegevoegd na succesvolle afhankelijkheidsinstallatie.
    """
    validate_registry(registry)
    if plugin_id not in registry['plugins']:
        raise ValueError('Onbekende plugin: ' + str(plugin_id))
    if not isinstance(installed_libraries, dict) or not isinstance(installed_plugins, (dict, type(None))):
        raise TypeError('Ongeldige geïnstalleerde componenten')
    installed_plugins = installed_plugins or {}
    actions = []
    for name, constraint in registry['plugins'][plugin_id]['requires'].items():
        current = installed_libraries.get(name)
        if current is not None and satisfies(current, constraint):
            continue
        target = registry['libraries'][name]
        if not satisfies(target['version'], constraint):
            raise ValueError(name + ': catalogusversie voldoet niet aan ' + constraint)
        for other_id in installed_plugins:
            if other_id == plugin_id:
                continue
            if other_id not in registry['plugins']:
                raise ValueError('Compatibiliteit onbekend voor geïnstalleerde plugin ' + other_id)
            other_constraint = registry['plugins'][other_id]['requires'].get(name)
            if other_constraint and not satisfies(target['version'], other_constraint):
                raise ValueError(name + ': versie ' + target['version'] +
                                 ' is incompatibel met ' + other_id)
        actions.append({'id': name, 'type': 'library',
                        'action': 'install' if current is None else 'update',
                        'from_version': current, **target})
    return actions
