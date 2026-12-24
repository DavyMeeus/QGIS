"""Plan een update na QGIS-afsluiting met een procesveilige macOS-lock.

De lock is een flock op een blijvend bestand per QGIS-profiel. De file descriptor
wordt doorgegeven aan de helper, zodat de lock ook na QGIS-afsluiting blijft
bestaan. Het besturingssysteem geeft hem vrij bij procesbeëindiging/crash.
"""
import fcntl
import json
import os
import stat
import subprocess
from pathlib import Path
from qgis.core import QgsApplication


def schedule_after_exit(job_path):
    """Start maximaal een helper per QGIS-profiel; retourneer het resultaatpad."""
    job = Path(job_path).resolve()
    profile = Path(QgsApplication.qgisSettingsDirPath()).resolve()
    if profile not in job.parents:
        raise ValueError('Installatieopdracht staat buiten het actieve QGIS-profiel')
    if not job.is_file():
        raise FileNotFoundError(f'Installatieopdracht ontbreekt: {job}')
    json.loads(job.read_text(encoding='utf-8'))

    helper = Path(__file__).resolve().parents[1] / 'post_exit_update.py'
    if not helper.is_file():
        raise FileNotFoundError(f'Offline-installer ontbreekt: {helper}')
    interpreter = Path('/usr/bin/python3')
    if not interpreter.is_file():
        raise RuntimeError('macOS systeem-Python ontbreekt')

    # De lockfile blijft bestaan; verwijder hem nooit, ook niet na een crash.
    lock_path = profile / 'awv_pending_updates' / '.awv_update.lock'
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_CREAT | os.O_RDWR
    if hasattr(os, 'O_NOFOLLOW'):
        flags |= os.O_NOFOLLOW
    lock_fd = os.open(str(lock_path), flags, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(lock_fd).st_mode):
            raise ValueError('Ongeldig lockbestand')
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError('Er is al een AWV-update gepland of in uitvoering') from exc

        status = job.parent / 'result.json'
        log = job.parent / 'install.log'
        qgis_pid = os.getpid()
        # Alleen de houder van de lock mag het vorige resultaat wissen.
        status.unlink(missing_ok=True)
        with log.open('ab') as output:
            output.write((
                '\n=== AWV offline-installatie ===\n'
                f'QGIS PID: {qgis_pid}\n'
                f'Helper: {helper}\n'
                f'Installatieopdracht: {job}\n'
            ).encode('utf-8'))
            output.flush()
            process = subprocess.Popen(
                [str(interpreter), str(helper), str(job), str(qgis_pid), str(lock_fd)],
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                close_fds=True,
                pass_fds=(lock_fd,),
            )
            output.write(f'Helper PID: {process.pid}\n'.encode('utf-8'))
            output.flush()
        return status
    finally:
        # De helper erft dezelfde open file description en houdt de flock vast.
        os.close(lock_fd)
