# AWV Toolbox Manager v0.4.0 - fase 2B backend (testpakket)

Dit pakket bevat de nieuwe batch-installatiekern, fase 2A en fase 1. Het is
**geen installeerbare QGIS-plugin** en mag niet als release v0.4.0 worden gepubliceerd.

## Nieuwe bestanden
- `awv_toolbox_manager/services/batch_install_service.py`
- `tests/test_batch_install.py`

## Bestaande bestanden
De bestaande `plugin.py`, `offline_install.py`, `post_exit_update.py`,
`release_download_service.py` en `install_workflow.py` blijven onaangeroerd.

## Installeren in ontwikkelproject
1. Maak een backup van QGIS_Git.
2. Pak deze ZIP uit in QGIS_Git (de root, niet in awv_toolbox_manager).
3. Voer uit:
   `python3 -m unittest discover -s tests -p 'test_batch_install.py' -v`
4. Voer de fase 1 en 2A-tests opnieuw uit.

## Werking
- `install_batch_offline` valideert alle ZIP-bestanden voordat iets verandert.
- Volgorde: awv_common naar `<profiel>/python/awv_common`, daarna plugin naar
  `<profiel>/python/plugins/<plugin_id>`.
- Bij een fout worden reeds gewijzigde mappen teruggezet.
- Symlinks worden niet overschreven.
- De functie mag uitsluitend na volledige afsluiting van QGIS worden gebruikt.

## Nog nodig voor de complete fase 2B
- QGIS-netwerkservice laten downloaden van type `library`.
- Catalogus- en resolverresultaat verbinden met een GUI-bevestiging.
- Alle downloads veilig stagen in een profielgebonden batch-job.
- `post_exit_update.py` laten dispatchen naar deze batchinstaller, zonder
  de bestaande zelfupdate of individuele pluginupdates te verstoren.
- End-to-end QGIS AWV_Test en rollbacktest bij fouten tijdens de tweede rename.

De batchinstaller is unit-getest met synthetische ZIP-bestanden, niet met
gepubliceerde GitHub-assets. Hij is nog niet vanuit de Manager aanroepbaar.
