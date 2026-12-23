# AWV Toolbox Manager v0.4.0 - fase 1 (geen volledige release)

Dit is een **aanvullingspakket** voor QGIS_Git, geen installeerbare QGIS-plugin.
Pak uit in de root van QGIS_Git; bestaande bestanden worden niet overschreven.

Nieuwe bestanden:
- config/dependencies.json
- awv_toolbox_manager/services/dependency_resolver.py
- tests/test_dependency_resolver.py

De resolver berekent een plan maar installeert nog niets. Het is bewust nog
niet gekoppeld aan plugin.py, omdat de huidige offline updater alleen
QGIS-pluginpakketten ondersteunt en awv_common geen metadata.txt heeft.

De release-URL voor awv_common v0.1.0 in dependencies.json is de **bedoelde**
GitHub-release. Publiceer die release met exact de opgegeven ZIP voordat je
later de automatische installatie activeert. De SHA-256 verwijst naar de eerder
gegenereerde awv_common_v0.1.0.zip; na herpakken moet de hash opnieuw worden
berekend. De compatibiliteitsrange >=0.1.0,<0.2.0 is voorlopig en moet in QGIS
functioneel worden getest.

Tests vanuit QGIS_Git:
    python3 -m unittest discover -s tests -p 'test_dependency_resolver.py' -v

Volgende fase: asynchrone bibliotheekdownload, pakketvalidatie, gecombineerde
transactionele offline-installatie en UI-integratie. Bestaande Manager-code
wordt in dit aanvullingspakket niet vervangen.
