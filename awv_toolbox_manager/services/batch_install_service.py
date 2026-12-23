"""Gecombineerde offline-installatie van Common en een QGIS-plugin.

Alle ZIPs worden VOOR wijziging gecontroleerd en uitgepakt. Bij een fout
worden alle al gewijzigde doelen teruggezet. Aanroepen uitsluitend na QGIS-exit.
Geen QGIS-imports; geschikt voor systeem-Python en geïsoleerde tests.
"""
import configparser
import json
import os
import re
import shutil
import tempfile
import uuid
import zipfile
from pathlib import Path
from .common_install_service import validate_common_zip, _package_version
from .dependency_resolver import _version


def _safe_plugin_zip(archive, tool):
    """Hergebruik de pure Python ZIP-validator van de Manager."""
    from .package_service import validate_plugin_zip
    validate_plugin_zip(archive, tool['id'], tool['sha256'])


def _extract(archive, stage):
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            dest = stage.joinpath(*member.filename.split('/'))
            if member.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with z.open(member) as src, dest.open('xb') as out:
                    shutil.copyfileobj(src, out)


def install_batch_offline(components, python_root, backup_root):
    """Installeer [bibliotheek, plugin] atomair qua bestandstoestand.

    components: lijst met id, type, version, zip_path, sha256.
    Alle downloads en toestemming moeten al geregeld zijn.
    """
    if not isinstance(components, list) or not components or len(components) > 2:
        raise ValueError('Verwacht 1 of 2 componenten')
    root, backups = Path(python_root), Path(backup_root)
    if not root.is_dir() or root.is_symlink() or backups.is_symlink():
        raise ValueError('Ongeldige Python- of backupmap')
    if backups.resolve() == root.resolve() or root.resolve() in backups.resolve().parents:
        raise ValueError('Backups moeten buiten de Python-map staan')
    if len({c['id'] for c in components}) != len(components):
        raise ValueError('Dubbele component-ID')
    if len(components) == 2 and [c['type'] for c in components] != ['library', 'plugin']:
        raise ValueError('Installatievolgorde moet bibliotheek, plugin zijn')
    stage = Path(tempfile.mkdtemp(prefix='.awv_batch_', dir=root))
    prepared = []
    changed = []
    try:
        # Eerst alle pakketten controleren en uitpakken; nog geen wijzigingen.
        for i, component in enumerate(components):
            ident, kind = component['id'], component['type']
            version = component['version']
            _version(version)
            if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', ident):
                raise ValueError('Ongeldige component-ID')
            archive = Path(component['zip_path'])
            if kind == 'library' and ident == 'awv_common':
                validate_common_zip(archive, component['sha256'])
                target = root / ident
            elif kind == 'plugin':
                _safe_plugin_zip(archive, component)
                target = root / 'plugins' / ident
                if not (root / 'plugins').is_dir() or (root / 'plugins').is_symlink():
                    raise ValueError('Pluginmap ontbreekt of is een symlink')
            else:
                raise ValueError('Niet ondersteund componenttype')
            if target.is_symlink() or (target.exists() and not target.is_dir()):
                raise ValueError('Ontwikkelkoppeling of ongeldig doel: ' + ident)
            extracted = stage / ('pkg_' + str(i))
            extracted.mkdir()
            _extract(archive, extracted)
            candidate = extracted / ident
            if kind == 'library':
                actual = _package_version(candidate / '__init__.py')
            else:
                parser = configparser.ConfigParser(interpolation=None)
                with (candidate / 'metadata.txt').open(encoding='utf-8-sig') as stream:
                    parser.read_file(stream)
                actual = parser.get('general', 'version')
                minimum = parser.get('general', 'qgisMinimumVersion', fallback='')
                if not minimum.startswith('4.'):
                    raise ValueError('QGIS 4-compatibiliteit niet verklaard')
            if actual != version:
                raise ValueError('Versieverschil in ' + ident)
            prepared.append((ident, target, candidate))
        # Alle pakketten zijn geldig: pas nu installeren.
        backups.mkdir(parents=True, exist_ok=True)
        for ident, target, candidate in prepared:
            old = stage / ('old_' + ident)
            existed = target.exists()
            if existed:
                shutil.copytree(target, backups / (ident + '_' + uuid.uuid4().hex), symlinks=True)
                os.replace(target, old)
            changed.append((target, old, existed))
            os.replace(candidate, target)
        return {'installed': [c[0] for c in prepared], 'restart_required': True}
    except Exception:
        for target, old, existed in reversed(changed):
            if target.exists():
                shutil.rmtree(target)
            if existed and old.exists():
                os.replace(old, target)
        raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)
