# AWV Toolbox Manager v0.4.0 - fase 2A (offline Common-backend)

Dit aanvullingspakket is **geen volledige installeerbare QGIS-plugin**.
Plaats de bestanden in de projectroot `QGIS_Git`. Bestaande bestanden blijven intact.

Toegevoegd:
- `awv_toolbox_manager/services/common_install_service.py`
- `tests/test_common_install.py`

Uit fase 1 opnieuw opgenomen:
- `config/dependencies.json`
- `awv_toolbox_manager/services/dependency_resolver.py`
- `tests/test_dependency_resolver.py`

Tests (Terminal vanuit QGIS_Git):
`python3 -m unittest discover -s tests -p 'test_dependency_resolver.py' -v`
`python3 -m unittest discover -s tests -p 'test_common_install.py' -v`

## Status
- Validatie van Common ZIP: SHA-256, paden, ZIP-integriteit, limieten, symlinks.
- Installatie van Common in een expliciete `python_root` met reservekopie.
- Geen installatie vanuit actieve QGIS: alleen offline aanroepen na afsluiten.
- Nog **niet** aangesloten op de GUI/downloadservice/offline-installatiejobs.
- Nog geen gezamenlijke rollback wanneer de afhankelijke plugin daarna faalt.
- Publiceer dit pakket niet als v0.4.0-release.

## Volgende subfase 2B
- Downloadservice uitbreiden met `type=library`.
- Staging van alle benodigde componenten voor afsluiten QGIS.
- Eén gecombineerde installatieopdracht met volledige rollback.
- Resultaatmeldingen en QGIS AWV_Test-integratietest.

## Releasegegevens
De Common-URL in `dependencies.json` is een geplande GitHub Release, niet
onafhankelijk geverifieerd. De SHA-256 geldt uitsluitend voor de eerder
gegenereerde `awv_common_v0.1.0.zip`.
