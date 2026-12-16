"""AWV offline updater. Run met systeem-Python nadat QGIS volledig is afgesloten.

Voorbeeld:
 python3 offline_install.py /pad/naar/update.json

Dit script heeft geen QGIS-afhankelijkheid en wijzigt alleen de opgegeven
pluginmap na expliciete bevestiging. Niet uitvoeren terwijl QGIS draait.
"""
import configparser
import hashlib
import json
import os
import re
import shutil
import sys
import subprocess
import tempfile
import zipfile
from pathlib import Path
from datetime import datetime, timezone


def fail(message):
    raise RuntimeError(message)


def validate(job):
    plugin_id = job['plugin_id']
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', plugin_id):
        fail('Ongeldige plugin-ID')
    expected = job['sha256']
    if not re.fullmatch(r'[a-fA-F0-9]{64}', expected):
        fail('Ongeldige SHA-256')
    archive = Path(job['zip_path'])
    if archive.is_symlink() or not archive.is_file() or archive.stat().st_size > 100 * 1024 * 1024:
        fail('Ongeldig of te groot ZIP-bestand')
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest.lower() != expected.lower():
        fail('SHA-256 komt niet overeen')
    with zipfile.ZipFile(archive) as z:
        names = set()
        total = 0
        for member in z.infolist():
            name = member.filename
            parts = name.split('/')
            mode = member.external_attr >> 16
            import stat
            if (not name or '\\' in name or name.startswith('/') or '\x00' in name
                or any(p in ('', '.', '..', '__MACOSX', '.DS_Store') or p.startswith('._')
                       for p in parts[:-1]) or parts[0] != plugin_id
                or stat.S_IFMT(mode) not in (0, stat.S_IFDIR, stat.S_IFREG)
                or member.flag_bits & 1 or name in names):
                fail('Onveilig ZIP-lid: ' + name)
            names.add(name)
            total += member.file_size
            if total > 300 * 1024 * 1024 or len(names) > 2000:
                fail('ZIP-limieten overschreden')
        if not {plugin_id + '/__init__.py', plugin_id + '/metadata.txt'} <= names:
            fail('Pluginbestanden ontbreken')
        if z.testzip() is not None:
            fail('ZIP beschadigd')
    return archive


def run(job_file, *, confirm=True):
    job_path = Path(job_file).resolve()
    job = json.loads(job_path.read_text(encoding='utf-8'))
    archive = validate(job)
    root = Path(job['plugin_root'])
    backups = Path(job['backup_root'])
    plugin_id = job['plugin_id']
    target = root / plugin_id
    if not root.is_dir() or root.is_symlink() or target.is_symlink():
        fail('Pluginmap ontbreekt of is een ontwikkelkoppeling')
    if target.exists() and not target.is_dir():
        fail('Plugindoel is geen map')
    if backups.is_symlink() or backups.resolve() == root.resolve() or root.resolve() in backups.resolve().parents:
        fail('Reservekopieën moeten buiten de pluginmap staan')
    if confirm:
        # Extra beveiliging op macOS: weigeren als QGIS nog draait.
        if sys.platform == 'darwin':
            check = subprocess.run(['pgrep', '-f', '/QGIS[^/]*/Contents/MacOS/|QGIS-final-'],
                                   capture_output=True, text=True)
            if check.returncode == 0:
                fail('QGIS lijkt nog actief. Sluit QGIS volledig af.')
        print('Plugin:', plugin_id, 'nieuwe versie:', job['version'])
        print('Doel:', target)
        if input('QGIS volledig afgesloten? Typ exact INSTALLEREN: ') != 'INSTALLEREN':
            fail('Geen toestemming')
    stage = Path(tempfile.mkdtemp(prefix='.awv_stage_', dir=root))
    parked = stage / '.old'
    backup = None
    moved = False
    try:
        with zipfile.ZipFile(archive) as z:
            for member in z.infolist():
                dest = stage.joinpath(*member.filename.split('/'))
                if member.is_dir():
                    dest.mkdir(parents=True, exist_ok=True)
                else:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(member) as src, dest.open('xb') as dst:
                        shutil.copyfileobj(src, dst)
        candidate = stage / plugin_id
        config = configparser.ConfigParser(interpolation=None)
        with (candidate / 'metadata.txt').open(encoding='utf-8-sig') as stream:
            config.read_file(stream)
        if config.get('general', 'version') != job['version']:
            fail('Versie in metadata.txt wijkt af')
        minimum = config.get('general', 'qgisMinimumVersion', fallback='')
        if not minimum.startswith('4.'):
            fail('QGIS 4-compatibiliteit niet verklaard')
        if target.exists():
            backups.mkdir(parents=True, exist_ok=True)
            backup = backups / (plugin_id + '_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
            if backup.exists():
                fail('Reservekopie bestaat al')
            shutil.copytree(target, backup, symlinks=True)
            os.replace(target, parked)
            moved = True
        try:
            os.replace(candidate, target)
        except Exception:
            if moved:
                os.replace(parked, target)
                moved = False
            raise
        print('Geïnstalleerd:', target)
        print('Reservekopie:', backup or 'geen vorige installatie')
        print('Herstart QGIS en test de plugin.')
        return True
    finally:
        # Bij een onvolledige rollback blijft de geparkeerde versie bewaard.
        if not parked.exists() or target.exists():
            shutil.rmtree(stage, ignore_errors=True)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Gebruik: python3 offline_install.py /pad/naar/update.json')
    try:
        run(sys.argv[1])
    except Exception as exc:
        sys.exit('INSTALLATIE AFGEBROKEN: ' + str(exc))
