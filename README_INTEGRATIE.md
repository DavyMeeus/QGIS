# AWV Toolbox Manager v0.4.0 - fase 2B integratie (TEST)

**Geen definitieve GitHub Release.** Patch voor je bestaande QGIS_Git, niet
rechtstreeks installeren als plugin-ZIP. Test eerst met AWV_Test.

## Installatie in PyCharm
1. Maak een backup van `awv_toolbox_manager` en `config`.
2. Pak deze ZIP uit in de root `QGIS_Git` (met behoud van de paden).
3. De patch vervangt `plugin.py`, `post_exit_update.py` en
   `services/release_download_service.py`. Vergelijk die bestanden met je
   actuele 0.3.8-code voordat je ze overneemt.
4. De nieuwe modules en tests worden toegevoegd. `metadata.txt`,
   `version_utils.py`, `toolbar_manager.py`, `manager_dialog.py` en
   `self_update_service.py` worden niet gewijzigd.
5. `awv_toolbox_manager/config/dependencies.json` is de lokaal meegeleverde
   versie van het register. `config/dependencies.json` blijft de bron in Git.
6. Controleer dat de Common-release-URL en SHA-256 verwijzen naar het
   daadwerkelijk gepubliceerde bestand. Een opnieuw gebouwde ZIP krijgt een
   andere SHA-256.

## Tests
Vanuit QGIS_Git:
```
python3 -m unittest discover -s tests -p 'test_dependency_resolver.py' -v
python3 -m unittest discover -s tests -p 'test_common_install.py' -v
python3 -m unittest discover -s tests -p 'test_batch_install.py' -v
python3 -m compileall -q awv_toolbox_manager
```

## Werking
- Bij klikken op de bestaande installatieknop wordt eerst het lokale
  dependencies-register gelezen en de benodigde Common-versie bepaald.
- Als Common al compatibel is, blijft de bestaande individuele pluginupdate.
- Als Common ontbreekt of niet compatibel is, downloadt de Manager eerst
  Common, dan de plugin, en valideert beide ZIP-bestanden.
- Na bevestiging wordt een batchjob gepland; de helper wacht op QGIS-exit.
- De offline-installer installeert Common en daarna de plugin met rollback.
- De bestaande Manager-zelfupdate volgt nog steeds het oude jobformaat.

## Nog te testen / beperkingen
- De QGIS-netwerkcallbacks en QGIS-profielpaden zijn nog niet in QGIS 4.4
  functioneel getest.
- De Common-release moet publiek bereikbaar zijn.
- De installer controleert alleen het minimum `qgisMinimumVersion=4.x` van de
  plugin; aanvullende QGIS-compatibiliteitscontrole blijft een releasegate.
- Gebruik niet in je productieprofiel voordat de volledige AWV_Test-test slaagt.
- Versie in metadata.txt is niet verhoogd; dit is een ontwikkelpatch.
