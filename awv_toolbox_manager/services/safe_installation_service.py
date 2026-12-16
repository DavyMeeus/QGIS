# =============================================================================
# AWV TOOLBOX MANAGER - VEILIGE INSTALLATIESERVICE
# =============================================================================
# Doel: een vooraf gedownload, gecontroleerd QGIS-pluginpakket installeren.
# QGIS 4.x | Python 3.12 | geen netwerkverzoeken of automatische activatie.
#
# VEILIGHEIDSREGELS
# - Alleen na expliciete toestemming van de gebruiker (confirmed=True).
# - Nooit een symbolische koppeling of een ontwikkelmap overschrijven.
# - SHA-256 en ZIP-structuur worden vooraf gecontroleerd.
# - Controle van metadata.txt, plugin-ID, versie en QGIS-compatibiliteit.
# - Eerst uitpakken naar een tijdelijke map, dan pas de plugin vervangen.
# - Vorige versie wordt bewaard buiten de QGIS-pluginmap.
# - Bij fouten tijdens de vervanging wordt de oude versie teruggezet.
# - Een bestaande actieve plugin wordt niet 'live' vervangen: sluit QGIS
#   of gebruik een apart testprofiel voor de daadwerkelijke installatie.
#
# Deze module is bewust NIET aan een GUI-knop gekoppeld. De Manager moet
# vooraf toestemming vragen en een veilige uitvoeringsfase kiezen.
# =============================================================================

import os
import re
import shutil
import tempfile
import uuid
import zipfile
from configparser import ConfigParser, Error as ConfigError
from datetime import datetime, timezone
from pathlib import Path

from .package_service import validate_plugin_zip, PackageValidationError
from .installation_service import plugin_root
from ..utils.version_utils import version_tuple


class InstallationError(RuntimeError):
    """Installatie afgebroken zonder opzettelijke wijziging van de broncode."""


def _read_metadata(folder):
    """Lees de metadata zonder plugin-code uit te voeren."""
    parser = ConfigParser(interpolation=None)
    try:
        with (folder / 'metadata.txt').open(encoding='utf-8-sig') as stream:
            parser.read_file(stream)
        version = parser.get('general', 'version').strip()
        minimum = parser.get('general', 'qgisMinimumVersion').strip()
        maximum = parser.get('general', 'qgisMaximumVersion', fallback='').strip()
    except (OSError, ConfigError, ValueError) as exc:
        raise InstallationError('Ongeldige metadata.txt: ' + str(exc)) from exc
    if not version_tuple(version):
        raise InstallationError('Pluginversie moet X.Y.Z zijn')
    if not re.fullmatch(r'\d+\.\d+(?:\.\d+)?', minimum):
        raise InstallationError('Ongeldige minimale QGIS-versie')
    if maximum and not re.fullmatch(r'\d+\.\d+(?:\.\d+)?', maximum):
        raise InstallationError('Ongeldige maximale QGIS-versie')
    return version, minimum, maximum


def _qgis_version_tuple(text):
    """Normaliseer bijvoorbeeld 4.4 naar (4,4,0)."""
    parts = [int(part) for part in text.split('.')]
    return tuple((parts + [0, 0])[:3])


def _check_compatibility(minimum, maximum, running_qgis):
    current = _qgis_version_tuple(running_qgis)
    if current < _qgis_version_tuple(minimum):
        raise InstallationError(f'QGIS {running_qgis} is ouder dan vereist {minimum}')
    if maximum and current > _qgis_version_tuple(maximum):
        raise InstallationError(f'QGIS {running_qgis} is nieuwer dan ondersteund {maximum}')


def _check_target(target, root):
    """Weiger symlinks en ongeldige bestaande doelen."""
    if target.is_symlink():
        raise InstallationError('Ontwikkelkoppeling wordt nooit overschreven')
    if target.exists() and not target.is_dir():
        raise InstallationError('Doel bestaat maar is geen pluginmap')
    if target.exists() and (target / '.awv_install_lock').exists():
        raise InstallationError('Doelmap bevat een installatieslot')
    if root.is_symlink():
        raise InstallationError('Plugin-hoofdmap mag geen symbolische koppeling zijn')


def install_verified_zip(zip_path, plugin_id, expected_sha256, expected_version,
                         *, confirmed=False, qgis_version=None,
                         plugin_directory=None, backup_directory=None,
                         dependencies_ok=False):
    """Installeer een goedgekeurd ZIP-bestand met herstel bij vervangfouten.

    Deze functie is bedoeld voor een gecontroleerde installatiefase waarin
    QGIS de betreffende plugin niet geladen heeft. Niet rechtstreeks vanuit
    een actieve plugin-updateknop aanroepen.

    Parameters
    ----------
    confirmed : bool
        Alleen True na een afzonderlijke gebruikersbevestiging.
    dependencies_ok : bool
        Alleen True na geslaagde dependency_service-controle.
    qgis_version : str
        Werkelijke versie van de doel-QGIS, bijvoorbeeld '4.4.0'.
    plugin_directory : Path | None
        Standaard actieve QGIS-pluginmap. Optioneel voor geïsoleerde tests.
    backup_directory : Path | None
        Reservekopieën buiten de pluginmap. Standaard in profielmap.

    Returns
    -------
    dict
        Nieuwe versie, locatie en eventueel pad van de reservekopie.

    LET OP: het resultaat garandeert bestandsinstallatie, niet dat QGIS
    de plugin kan laden. Dat vereist een herstart en een aparte rooktest.
    """
    if confirmed is not True:
        raise InstallationError('Installatie vereist expliciete toestemming')
    if dependencies_ok is not True:
        raise InstallationError('Afhankelijkheden zijn nog niet goedgekeurd')
    if not isinstance(qgis_version, str) or not re.fullmatch(r'\d+\.\d+\.\d+', qgis_version):
        raise InstallationError('Geef de werkelijke QGIS-versie X.Y.Z op')
    if not version_tuple(expected_version):
        raise InstallationError('Ongeldige verwachte pluginversie')

    root = Path(plugin_directory) if plugin_directory is not None else plugin_root()
    if not root.is_dir():
        raise InstallationError('QGIS-pluginmap bestaat niet')
    if root.is_symlink():
        raise InstallationError('QGIS-pluginmap is een symbolische koppeling')
    target = root / plugin_id

    # De ZIP-validator controleert de ID voordat het pad gebruikt wordt.
    try:
        package = validate_plugin_zip(zip_path, plugin_id, expected_sha256)
    except (PackageValidationError, OSError) as exc:
        raise InstallationError('Pakket afgekeurd: ' + str(exc)) from exc

    _check_target(target, root)

    # Staging in dezelfde parent: rename is daardoor op hetzelfde volume.
    stage_parent = Path(tempfile.mkdtemp(prefix='.awv_stage_', dir=root))
    staged_plugin = stage_parent / plugin_id
    backup_root = (Path(backup_directory) if backup_directory is not None
                   else root.parent / 'awv_plugin_backups')
    backup = None
    moved_old = False
    installed_new = False
    try:
        # Veilige extractie: geen extractall op ongecontroleerde archieven.
        with zipfile.ZipFile(zip_path) as archive:
            for member in archive.infolist():
                destination = stage_parent.joinpath(*member.filename.split('/'))
                if member.is_dir():
                    destination.mkdir(parents=True, exist_ok=True)
                    continue
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source, destination.open('xb') as output:
                    shutil.copyfileobj(source, output)

        version, minimum, maximum = _read_metadata(staged_plugin)
        if version != expected_version:
            raise InstallationError(f'Versie in ZIP ({version}) wijkt af van verwacht ({expected_version})')
        _check_compatibility(minimum, maximum, qgis_version)
        if not (staged_plugin / '__init__.py').is_file():
            raise InstallationError('Plugin mist __init__.py')

        # Laat een bestaande installatie ongemoeid als ze een symlink is.
        _check_target(target, root)
        if target.exists():
            if backup_root.is_symlink():
                raise InstallationError('Reservekopiemap mag geen symlink zijn')
            backup_root.mkdir(parents=True, exist_ok=True)
            if backup_root.resolve() == root.resolve() or root.resolve() in backup_root.resolve().parents:
                raise InstallationError('Reservekopieën moeten buiten de pluginmap staan')
            stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
            backup = backup_root / f'{plugin_id}_{stamp}_{uuid.uuid4().hex[:8]}'
            if backup.exists() or backup.is_symlink():
                raise InstallationError('Reservekopie bestaat al')
            # De backup staat mogelijk op een ander volume: copytree is veiliger.
            shutil.copytree(target, backup, symlinks=True)
            # Oude versie pas verplaatsen nadat de backup compleet is.
            old_parked = stage_parent / '.old_plugin'
            os.replace(target, old_parked)
            moved_old = True
        else:
            old_parked = None

        os.replace(staged_plugin, target)
        installed_new = True
        # De oude versie blijft veilig in backup_root bewaard.
        return {'installed': True, 'plugin_id': plugin_id,
                'version': version, 'path': str(target),
                'backup': str(backup) if backup else None,
                'sha256': package['sha256'], 'restart_required': True}

    except Exception as exc:
        # Herstel na mislukte vervanging: verwijder alleen de nieuwe map
        # als deze in deze transactie daadwerkelijk geplaatst is.
        try:
            if installed_new and target.exists():
                shutil.rmtree(target)
            if moved_old and old_parked is not None and old_parked.exists():
                os.replace(old_parked, target)
        except OSError as rollback_exc:
            raise InstallationError(
                f'Installatie mislukt ({exc}); herstel mislukt ({rollback_exc}). '
                f'Controleer reservekopie: {backup}'
            ) from exc
        raise InstallationError('Installatie afgebroken: ' + str(exc)) from exc
    finally:
        # Bij mislukte rollback kan de geparkeerde oude versie hier staan:
        # bewaar die dan in plaats van haar te verwijderen.
        parked = stage_parent / '.old_plugin'
        if installed_new or not parked.exists():
            shutil.rmtree(stage_parent, ignore_errors=True)
