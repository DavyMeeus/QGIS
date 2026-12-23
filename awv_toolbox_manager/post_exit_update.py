"""Los proces: wacht tot QGIS is afgesloten en voer goedgekeurde update uit.

Dit script heeft geen QGIS-imports en schrijft het resultaat naar result.json.
Het wordt alleen gestart na expliciete bevestiging in het beheerscherm.
"""
import json
import os
import sys
import time
from pathlib import Path
from offline_install import run
from services.batch_install_service import install_batch_offline


def process_exists(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def main(job_file, qgis_pid):
    job = Path(job_file).resolve()
    result = job.parent / 'result.json'
    pid = int(qgis_pid)
    # Maximaal 24 uur wachten; na afloop blijft de bestaande plugin intact.
    deadline = time.monotonic() + 24 * 60 * 60
    while process_exists(pid):
        if time.monotonic() >= deadline:
            result.write_text(json.dumps({'ok': False, 'message': 'QGIS niet binnen 24 uur afgesloten'}))
            return 1
        time.sleep(2)
    # Laat het OS nog even bestanden en locks vrijgeven.
    time.sleep(3)
    try:
        data = json.loads(job.read_text(encoding='utf-8'))
        if data.get('kind') == 'batch':
            install_batch_offline(data['components'], data['python_root'], data['backup_root'])
        else:
            run(str(job), confirm=False)
        result.write_text(json.dumps({'ok': True, 'message': 'Update geïnstalleerd; controleer de plugin na opstart'}))
        return 0
    except Exception as exc:
        result.write_text(json.dumps({'ok': False, 'message': str(exc)}))
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
