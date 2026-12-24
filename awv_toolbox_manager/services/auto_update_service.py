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
    """Start de offline-installer en registreer diagnostische informatie."""

    job = Path(job_path).resolve()

    profile = Path(QgsApplication.qgisSettingsDirPath()).resolve()

    if profile not in job.parents:
        raise ValueError(
            "Installatieopdracht staat buiten het actieve QGIS-profiel"
        )

    # Controleer of de installatieopdracht geldig is.
    json.loads(job.read_text(encoding="utf-8"))

    helper = Path(__file__).resolve().parents[1] / "post_exit_update.py"

    if not helper.is_file():
        raise FileNotFoundError(
            f"Offline-installer ontbreekt: {helper}"
        )

    interpreter = Path("/usr/bin/python3")

    if not interpreter.is_file():
        raise RuntimeError(
            "macOS systeem-Python ontbreekt"
        )

    status = job.parent / "result.json"
    log = job.parent / "install.log"

    status.unlink(missing_ok=True)

    qgis_pid = os.getpid()

    with log.open("ab") as output:

        output.write(
            (
                f"\n=== AWV offline-installatie ===\n"
                f"QGIS PID: {qgis_pid}\n"
                f"Helper: {helper}\n"
                f"Installatieopdracht: {job}\n"
            ).encode("utf-8")
        )

        output.flush()

        process = subprocess.Popen(
            [
                str(interpreter),
                str(helper),
                str(job),
                str(qgis_pid),
            ],
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            close_fds=True,
        )

        output.write(
            f"Helper PID: {process.pid}\n".encode("utf-8")
        )

        output.flush()

    return status
