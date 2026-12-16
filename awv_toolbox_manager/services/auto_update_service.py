"""Plan een goedgekeurde update na het afsluiten van QGIS.

De plugin zelf vervangt nooit bestanden tijdens een actieve QGIS-sessie.
Een los Python-proces wacht tot QGIS afgesloten is en voert de offline
installatie uit. De vorige plugin wordt eerst veiliggesteld.
"""
import json
import os
import subprocess
from pathlib import Path
from qgis.core import QgsApplication


def schedule_after_exit(job_path):
    """Start een achtergrondhelper die pas na QGIS-afsluiting installeert."""
    job = Path(job_path)
    data = json.loads(job.read_text(encoding='utf-8'))
    profile = Path(QgsApplication.qgisSettingsDirPath()).resolve()
    if profile not in job.resolve().parents:
        raise ValueError('Installatieopdracht staat buiten het actieve QGIS-profiel')
    helper = Path(__file__).resolve().parents[1] / 'post_exit_update.py'
    status = job.parent / 'result.json'
    status.unlink(missing_ok=True)
    log = job.parent / 'install.log'
    # Gebruik de macOS systeem-Python; helper gebruikt uitsluitend standaardmodules.
    interpreter = '/usr/bin/python3' if os.name == 'posix' and Path('/usr/bin/python3').exists() else None
    if interpreter is None:
        raise RuntimeError('Geen ondersteunde systeem-Python voor offline installatie')
    with log.open('ab') as output:
        subprocess.Popen(
            [interpreter, str(helper), str(job), str(os.getpid())],
            stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            start_new_session=True, close_fds=True,
        )
    return status
