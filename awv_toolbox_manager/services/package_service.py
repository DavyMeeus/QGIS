# =============================================================================
# AWV TOOLBOX MANAGER - PACKAGE SERVICE
# =============================================================================
# Doel: een lokaal gedownload ZIP-installatiepakket VEILIG controleren.
# Deze module downloadt, installeert of extraheert niets.
#
# Downloaden gebeurt later via de bestaande QGIS-netwerkservice.
# Controleer vooraf de SHA-256-hash van een goedgekeurde GitHub Release.
# =============================================================================

import hashlib
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath

MAX_ZIP_BYTES = 100 * 1024 * 1024       # 100 MiB gecomprimeerd
MAX_UNPACKED_BYTES = 300 * 1024 * 1024  # 300 MiB uitgepakt
MAX_MEMBERS = 2000


class PackageValidationError(ValueError):
    """Het ZIP-pakket voldoet niet aan de installatievoorwaarden."""


def sha256_file(path):
    """Bereken SHA-256 zonder het hele bestand in geheugen te laden."""
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def validate_plugin_zip(zip_path, plugin_id, expected_sha256):
    """Controleer ZIP-structuur, integriteit en veilige bestandsnamen.

    Vereist:
    - expliciete SHA-256 uit een vertrouwde release-catalogus;
    - exact een hoofdmap met naam plugin_id;
    - metadata.txt en __init__.py binnen die hoofdmap;
    - geen __MACOSX, AppleDouble, padtraversal of symlinks;
    - limieten op bestandsgrootte en aantal bestanden.

    Parameters
    ----------
    zip_path : str | Path
        Lokaal pad naar het reeds gedownloade ZIP-bestand.
    plugin_id : str
        Verwachte QGIS-pluginmap, bv. fietspaden_trimble_geo7x.
    expected_sha256 : str
        SHA-256-hexwaarde van een gecontroleerde release.

    Returns
    -------
    dict
        Samenvatting van het gecontroleerde pakket. Geen installatie.
    """
    if not isinstance(plugin_id, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', plugin_id):
        raise PackageValidationError('Ongeldige plugin-ID')
    if not isinstance(expected_sha256, str) or not re.fullmatch(r'[a-fA-F0-9]{64}', expected_sha256):
        raise PackageValidationError('Geldige verwachte SHA-256 is verplicht')

    path = Path(zip_path)
    if not path.is_file() or path.is_symlink():
        raise PackageValidationError('ZIP-bestand ontbreekt of is een symbolische koppeling')
    if path.stat().st_size > MAX_ZIP_BYTES:
        raise PackageValidationError('ZIP-bestand is te groot')

    actual_sha256 = sha256_file(path)
    if actual_sha256.lower() != expected_sha256.lower():
        raise PackageValidationError('SHA-256 komt niet overeen met de goedgekeurde release')

    if not zipfile.is_zipfile(path):
        raise PackageValidationError('Geen geldig ZIP-bestand')

    required = {f'{plugin_id}/metadata.txt', f'{plugin_id}/__init__.py'}
    seen = set()
    total_size = 0

    try:
        with zipfile.ZipFile(path, 'r') as archive:
            members = archive.infolist()
            if not members or len(members) > MAX_MEMBERS:
                raise PackageValidationError('Ongeldig aantal bestanden in ZIP')

            for member in members:
                name = member.filename
                parts = PurePosixPath(name).parts
                if (not name or '\\' in name or name.startswith('/')
                        or '\x00' in name or any(part in ('.', '..') for part in name.split('/'))
                        or not parts or parts[0] != plugin_id
                        or any(part == '__MACOSX' or part.startswith('._') or part == '.DS_Store'
                               for part in parts)):
                    raise PackageValidationError(f'Onveilig of ongewenst ZIP-pad: {name!r}')
                if name in seen:
                    raise PackageValidationError(f'Dubbel ZIP-pad: {name!r}')
                seen.add(name)

                mode = (member.external_attr >> 16) & 0xFFFF
                file_type = stat.S_IFMT(mode)
                if file_type not in (0, stat.S_IFREG, stat.S_IFDIR):
                    raise PackageValidationError(f'Speciale bestanden of symlinks niet toegestaan: {name!r}')
                if member.flag_bits & 0x1:
                    raise PackageValidationError('Versleutelde ZIP-bestanden zijn niet toegestaan')
                total_size += member.file_size
                if total_size > MAX_UNPACKED_BYTES:
                    raise PackageValidationError('Uitgepakte inhoud is te groot')

            if not required.issubset(seen):
                raise PackageValidationError('metadata.txt of __init__.py ontbreekt in de pluginmap')
            # Controleer ook de CRC van alle leden zonder iets uit te pakken.
            bad_member = archive.testzip()
            if bad_member:
                raise PackageValidationError(f'Beschadigd ZIP-lid: {bad_member}')
    except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
        raise PackageValidationError(f'ZIP-controle mislukt: {exc}') from exc

    return {
        'valid': True,
        'plugin_id': plugin_id,
        'sha256': actual_sha256,
        'members': len(seen),
        'unpacked_bytes': total_size,
    }
