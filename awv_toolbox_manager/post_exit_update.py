"""
AWV Toolbox Manager - Offline installatiehelper.

Werking:
1. Registreert het starten van de helper.
2. Wacht totdat het oorspronkelijke QGIS-proces afgesloten is.
3. Controleert de installatieopdracht.
4. Voert de bestaande offline-installer uit.
5. Schrijft het resultaat naar result.json.

Beveiliging:
- Geen QGIS-imports.
- Installatie uitsluitend na afsluiten van QGIS.
- Bestaande ZIP-, SHA-256- en symlinkcontroles blijven behouden.
- Geen automatische verwijdering van ontwikkelkoppelingen.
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
    """Schrijf een diagnostische melding naar install.log."""

    timestamp = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    with log_file.open("a", encoding="utf-8") as stream:
        stream.write(f"[{timestamp}] {message}\n")
        stream.flush()


def process_exists(pid):
    """Controleer of een procesnummer nog bestaat."""

    try:
        os.kill(pid, 0)
        return True

    except ProcessLookupError:
        return False

    except PermissionError:
        return True


def write_result(result_file, success, message):
    """Schrijf het installatieresultaat."""

    data = {
        "ok": success,
        "message": message,
    }

    temporary = result_file.with_name(
        result_file.name + ".tmp"
    )

    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    os.replace(temporary, result_file)


def main(job_file, qgis_pid):
    """Wacht op QGIS en voer daarna de offline-installatie uit."""

    job = Path(job_file).resolve()
    result = job.parent / "result.json"
    log = job.parent / "install.log"

    try:
        pid = int(qgis_pid)

        if pid <= 0:
            raise ValueError("Ongeldig QGIS-procesnummer")

        log_message(
            log,
            f"Offline-helper gestart. "
            f"Helper PID={os.getpid()}, QGIS PID={pid}"
        )

        if not job.is_file():
            raise FileNotFoundError(
                f"Installatieopdracht ontbreekt: {job}"
            )

        # Lees de opdracht voordat QGIS wordt afgesloten.
        data = json.loads(
            job.read_text(encoding="utf-8")
        )

        log_message(
            log,
            f"Installatieopdracht geladen: {job}"
        )

        # Wacht maximaal 24 uur.
        deadline = time.monotonic() + 24 * 60 * 60

        log_message(
            log,
            "Wachten totdat QGIS volledig is afgesloten."
        )

        while process_exists(pid):

            if time.monotonic() >= deadline:
                raise TimeoutError(
                    "QGIS niet binnen 24 uur afgesloten"
                )

            time.sleep(2)

        log_message(
            log,
            "QGIS-proces beëindigd."
        )

        # Laat het besturingssysteem bestanden vrijgeven.
        time.sleep(3)

        log_message(
            log,
            "Offline-installatie wordt gestart."
        )

        if data.get("kind") == "batch":

            log_message(
                log,
                "Batchinstallatie: Common en plugin."
            )

            install_batch_offline(
                data["components"],
                data["python_root"],
                data["backup_root"],
            )

        else:

            log_message(
                log,
                "Gewone plugininstallatie."
            )

            run(str(job), confirm=False)

        write_result(
            result,
            True,
            "Update geïnstalleerd; controleer de plugin na opstart",
        )

        log_message(
            log,
            "Offline-installatie succesvol afgerond."
        )

        return 0

    except Exception as exc:

        message = str(exc)

        try:
            log_message(
                log,
                f"FOUT: {message}"
            )

            log_message(
                log,
                traceback.format_exc()
            )

        except Exception:
            pass

        try:
            write_result(
                result,
                False,
                message,
            )

        except Exception:
            pass

        return 1


if __name__ == "__main__":

    if len(sys.argv) != 3:
        print(
            "Gebruik: post_exit_update.py <update.json> <qgis_pid>",
            file=sys.stderr,
        )
        sys.exit(2)

    sys.exit(
        main(
            sys.argv[1],
            sys.argv[2],
        )
    )