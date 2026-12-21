# AWV Toolbox Manager 0.3.6 - zelfupdate (testversie)

## Installatie
- Test eerst in QGIS-profiel AWV_Test. Maak een reservekopie van de bestaande Manager.
- Vergelijk eventuele lokale aanpassingen in `services/dependency_service.py` voordat je de map vervangt.
- Deze ZIP bevat de map `awv_toolbox_manager/` op het hoogste niveau.
- De eerste installatie van 0.3.5 gebeurt handmatig; pas volgende releases kunnen via de nieuwe knop worden bijgewerkt.

## GitHub manifest
Plaats `config/releases.json` op de hoofdbranch van DavyMeeus/QGIS, bijvoorbeeld:

```json
{
  "version": "0.3.6",
  "release_notes": "Volgende Manager-versie",
  "download_url": "https://github.com/DavyMeeus/QGIS/releases/download/awv-toolbox-manager-v0.3.6/awv_toolbox_manager_v0.3.6.zip",
  "sha256": "VERVANG_DOOR_DE_64_HEXTEKENS_VAN_DE_ECHTE_RELEASE_ZIP"
}
```

Gebruik `shasum -a 256 awv_toolbox_manager_v0.3.6.zip` en neem de echte hash over.
De nieuwe knop verschijnt bij **Instellingen en updates**. Klik **Alles controleren**.
De bestaande manifest-URL is instelbaar; de standaard is `https://raw.githubusercontent.com/DavyMeeus/QGIS/main/config/releases.json`.

## Veiligheid en beperkingen
- Alleen een nieuwere semantische versie met geldige download-URL en SHA-256 kan worden geïnstalleerd.
- De bestaande downloadservice controleert het ZIP-bestand, de offline-updater controleert het opnieuw.
- De update wordt pas uitgevoerd na volledig afsluiten van QGIS; reservekopie wordt gemaakt.
- Een QGIS-installatie via een symlink wordt niet bijgewerkt.
- Deze versie is syntactisch getest, niet functioneel in QGIS 4.4 getest.
- Bewaar `config/releases.json` voor 0.3.5 zolang je 0.3.5 publiceert; zet pas 0.3.6 in het manifest als die release bestaat.
