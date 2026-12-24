"""Offline helper voor AWV Toolbox Manager (geen QGIS-imports).

Ontvangt een reeds exclusief vergrendelde file descriptor van de planner.
De lock blijft gedurende wachten, installatie en resultaatregistratie actief.
"""
import json
import os
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

from offline_install import run
from services.batch_install_service import install_batch_offline


def log_message(log_file, message):
    timestamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
    with log_file.open('a', encoding='utf-8') as stream:
        stream.write(f'[{timestamp}] {message}\n')


def process_exists(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def write_result(result_file, success, message):
    data = {'ok': success, 'message': message}
    temporary = result_file.with_name(result_file.name + '.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temporary, result_file)


def main(job_file, qgis_pid, lock_fd):
    job = Path(job_file).resolve()
    result = job.parent / 'result.json'
    log = job.parent / 'install.log'
    try:
        pid = int(qgis_pid)
        fd = int(lock_fd)
        if pid <= 0 or fd < 0:
            raise ValueError('Ongeldig procesnummer of lockdescriptor')
        # Controleer dat de descriptor bestaat. De lock is door planner verkregen.
        os.fstat(fd)
        log_message(log, f'Offline-helper gestart. Helper PID={os.getpid()}, QGIS PID={pid}')
        data = json.loads(job.read_text(encoding='utf-8'))
        log_message(log, f'Installatieopdracht geladen: {job}')
        deadline = time.monotonic() + 24 * 60 * 60
        log_message(log, 'Wachten totdat QGIS volledig is afgesloten.')
        while process_exists(pid):
            if time.monotonic() >= deadline:
                raise TimeoutError('QGIS niet binnen 24 uur afgesloten')
            time.sleep(2)
        log_message(log, 'QGIS-proces beëindigd.')
        time.sleep(3)
        log_message(log, 'Offline-installatie wordt gestart.')
        if data.get('kind') == 'batch':
            log_message(log, 'Batchinstallatie: Common en plugin.')
            install_batch_offline(data['components'], data['python_root'], data['backup_root'])
        else:
            log_message(log, 'Gewone plugininstallatie.')
            run(str(job), confirm=False)
        write_result(result, True, 'Update geïnstalleerd; controleer de plugin na opstart')
        log_message(log, 'Offline-installatie succesvol afgerond.')
        return 0
    except Exception as exc:
        try:
            log_message(log, f'FOUT: {exc}')
            log_message(log, traceback.format_exc())
        except Exception:
            pass
        try:
            write_result(result, False, str(exc))
        except Exception:
            pass
        return 1
    finally:
        # Niet verwijderen: flock wordt automatisch vrijgegeven bij close/crash.
        try:
            os.close(int(lock_fd))
        except (OSError, ValueError, TypeError):
            pass


if __name__ == '__main__':
    if len(sys.argv) != 4:
        print('Gebruik: post_exit_update.py <update.json> <qgis_pid> <lock_fd>', file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3]))
