"""AWV Common: gecontroleerde offline-installatie (geen QGIS-imports).

Deze module is bedoeld voor een later gecombineerd updateproces na QGIS-afsluiting.
De aanroeper moet eerst expliciete toestemming verkrijgen en QGIS-afsluiting
verifiëren. Gebruik deze functie nooit rechtstreeks vanuit de actieve GUI.
"""
import hashlib
import os
import re
import shutil
import stat
import tempfile
import uuid
import zipfile
from pathlib import Path, PurePosixPath

MAX_ZIP = 100 * 1024 * 1024
MAX_UNPACKED = 300 * 1024 * 1024
MAX_FILES = 2000
REQUIRED = {
    'awv_common/__init__.py',
    'awv_common/gis/__init__.py',
    'awv_common/io/__init__.py',
    'awv_common/utils/__init__.py',
}


def _digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def validate_common_zip(archive, sha256):
    """Valideer checksum, archiefpaden, types, limieten en inhoud."""
    archive = Path(archive)
    if not isinstance(sha256, str) or not re.fullmatch(r'[a-fA-F0-9]{64}', sha256):
        raise ValueError('Ongeldige SHA-256')
    if archive.is_symlink() or not archive.is_file() or archive.stat().st_size > MAX_ZIP:
        raise ValueError('ZIP ontbreekt, is een symlink of is te groot')
    if _digest(archive).lower() != sha256.lower():
        raise ValueError('SHA-256 komt niet overeen')
    seen, total = set(), 0
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            name = member.filename
            parts = PurePosixPath(name).parts
            mode = (member.external_attr >> 16) & 0xFFFF
            if (not name or '\\' in name or name.startswith('/') or '\x00' in name
                or not parts or parts[0] != 'awv_common'
                or any(p in ('.', '..', '__MACOSX', '.DS_Store') or p.startswith('._') for p in name.split('/'))
                or stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)
                or member.flag_bits & 1 or name in seen):
                raise ValueError('Onveilig ZIP-lid: ' + name)
            seen.add(name)
            total += member.file_size
            if total > MAX_UNPACKED or len(seen) > MAX_FILES:
                raise ValueError('ZIP-limieten overschreden')
        if not REQUIRED.issubset(seen):
            raise ValueError('AWV Common mist verplichte packagebestanden')
        if z.testzip() is not None:
            raise ValueError('Beschadigd ZIP-archief')
    return True


def _package_version(init_file):
    """Lees de letterlijke __version__ zonder code uit te voeren."""
    import ast
    tree = ast.parse(init_file.read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == '__version__' for t in node.targets):
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                return node.value.value
    raise ValueError('Geen letterlijke __version__ in awv_common/__init__.py')


def install_common_offline(archive, sha256, version, python_root, backup_root):
    """Installeer alleen awv_common met lokale rollback; QGIS moet uit zijn.

    De functie is niet bedoeld als volledige transactie met plugininstallaties.
    Een hogere orchestrator moet alle componenten eerst valideren en bij een
    latere pluginfout ook deze wijziging terugdraaien.
    """
    from .dependency_resolver import _version
    _version(version)
    validate_common_zip(archive, sha256)
    root = Path(python_root)
    backups = Path(backup_root)
    target = root / 'awv_common'
    if not root.is_dir() or root.is_symlink() or target.is_symlink():
        raise ValueError('Ongeldige Python-map of ontwikkelkoppeling')
    if target.exists() and not target.is_dir():
        raise ValueError('Doel is geen map')
    if backups.is_symlink() or backups.resolve() == root.resolve() or root.resolve() in backups.resolve().parents:
        raise ValueError('Reservekopieën moeten buiten de Python-map staan')
    stage = Path(tempfile.mkdtemp(prefix='.awv_common_stage_', dir=root))
    parked = stage / '.old'
    replaced = False
    backup = None
    try:
        with zipfile.ZipFile(archive) as z:
            for member in z.infolist():
                destination = stage.joinpath(*member.filename.split('/'))
                if member.is_dir():
                    destination.mkdir(parents=True, exist_ok=True)
                else:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(member) as src, destination.open('xb') as dst:
                        shutil.copyfileobj(src, dst)
        candidate = stage / 'awv_common'
        if _package_version(candidate / '__init__.py') != version:
            raise ValueError('Versie in Common-pakket wijkt af')
        if target.exists():
            backups.mkdir(parents=True, exist_ok=True)
            backup = backups / ('awv_common_' + uuid.uuid4().hex)
            shutil.copytree(target, backup, symlinks=True)
            os.replace(target, parked)
            replaced = True
        try:
            os.replace(candidate, target)
        except Exception:
            if replaced:
                os.replace(parked, target)
                replaced = False
            raise
        return {'installed': True, 'version': version, 'backup': str(backup) if backup else None,
                'path': str(target)}
    finally:
        if not parked.exists() or target.exists():
            shutil.rmtree(stage, ignore_errors=True)
