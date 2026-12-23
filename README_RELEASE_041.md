# AWV Toolbox Manager v0.4.1 - releasepakket (broncodepatch)

**Dit ZIP-bestand is GEEN volledige QGIS-plugin.** Het bevat uitsluitend de aangepaste bestanden voor je huidige, reeds gepubliceerde v0.4.0. Bouw de definitieve release-ZIP vanuit je ACTUELE PyCharm-project om het SVG-logo, de centrale werkbalk en alle lokale verbeteringen te behouden.

## Wijzigingen
- `services/batch_workflow.py`: gevalideerde JSON-cache in het QGIS-profiel; atomair opslaan; lokale basisconfiguratie.
- `plugin.py`: vóór installatie het centrale GitHub-register ophalen via bestaande asynchrone `GitHubService`, en bij 'Alles controleren' verversen.
- `config/dependencies.json`: Common 0.2.0 en Topologiecontrole >=0.2.0,<0.3.0.
- `metadata.txt` en `utils/version_utils.py`: 0.4.1.
- `tests/test_dependency_cache_041.py`: eenvoudige resolver-/configuratietests.

Bij een netwerkfout blijft de laatst geldige cache beschikbaar met een waarschuwing. Zonder cache gebruikt de Manager het meegeleverde register. Een ongeldige cache wordt niet stilzwijgend genegeerd. Downloads blijven SHA-256-gecontroleerd via bestaande services.

## Integratie in QGIS_Git
1. Maak een Git-commit of reservekopie.
2. Vergelijk vooral `plugin.py` met je actuele 0.4.0. Dit bestand is gebaseerd op de eerdere batchintegratie, niet op een nieuwe export van je Mac.
3. Kopieer de patchbestanden naar dezelfde paden in `QGIS_Git`. Vervang geen andere bestanden.
4. Controleer dat `awv_toolbox_manager/icons/icon.svg`, `gui/toolbar_manager.py`, `offline_install.py`, `post_exit_update.py` en alle services aanwezig blijven.
5. Test in `AWV_Test` en controleer `load_registry()` en de GitHub-verversing.

## Tests
`python3 -m compileall -q awv_toolbox_manager`
`python3 -m unittest discover -s tests -p 'test_dependency_resolver.py' -v`
`python3 -m unittest discover -s tests -p 'test_batch_install.py' -v`

## Release maken op Mac, vanuit QGIS_Git
`grep '^version=' awv_toolbox_manager/metadata.txt`
`grep '^VERSION =' awv_toolbox_manager/utils/version_utils.py`
`rm -f awv_toolbox_manager_v0.4.1.zip`
`COPYFILE_DISABLE=1 zip -r awv_toolbox_manager_v0.4.1.zip awv_toolbox_manager -x '*/.DS_Store' '*/__MACOSX/*' '*/._*' '*/__pycache__/*' '*/.git/*'`
`unzip -t awv_toolbox_manager_v0.4.1.zip`
`unzip -p awv_toolbox_manager_v0.4.1.zip awv_toolbox_manager/metadata.txt | grep '^version='`
`shasum -a 256 awv_toolbox_manager_v0.4.1.zip`

1. Commit en push de broncode (niet je venv of tijdelijke ZIP's).
2. Maak GitHub Release tag `awv-toolbox-manager-v0.4.1` met asset `awv_toolbox_manager_v0.4.1.zip`.
3. Pas `config/releases.json` aan volgens de bestaande structuur met versie, echte release-URL en nieuwe SHA-256; commit en push.
4. Test zelfupdate van 0.4.0 naar 0.4.1 in `AWV_Test`.
5. Pas daarna collega's laten bijwerken.

## Extra controle
Controleer of je `config/dependencies.json` op GitHub de Topologiecontrole-afhankelijkheid bevat. Een toekomstige cataloguswijziging vereist na v0.4.1 geen nieuwe Manager-release meer.
