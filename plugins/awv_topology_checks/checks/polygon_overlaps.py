"""Controle op overlappende polygonen binnen de actieve laag.

Per overlappend paar wordt via overlap_rules.json bepaald of het gaat om
een FOUT, een WAARSCHUWING of een toegestane overlap (negeren).
Een ruimtelijke index beperkt het aantal vergelijkingen.
Er worden geen geometrieen gewijzigd.
"""
from qgis.core import QgsSpatialIndex

from .overlap_rules import load_rules, classify, short_name
from ..utils.topology_logger import log, identity, coords
from ..utils.error_points import report


def check_polygon_overlaps(layer):
    """Meld overlappingen; geeft het aantal meldingen terug (fouten + waarschuwingen)."""
    try:
        rules = load_rules()
    except Exception as exc:
        log(f'OVERLAPREGELS NIET GELADEN: {exc}', True)
        return 1
    if 'typeURI' not in layer.fields().names():
        log('Polygoonoverlap overgeslagen: veld typeURI ontbreekt.', True)
        return 1

    features = {
        f.id(): f for f in layer.getFeatures()
        if not f.geometry().isNull() and not f.geometry().isEmpty()
    }
    index = QgsSpatialIndex()
    for feature in features.values():
        index.addFeature(feature)

    counts = {'fout': 0, 'waarschuwing': 0, 'negeren': 0}
    minimum = float(rules['min_oppervlakte'])

    for fid, feature in features.items():
        geom = feature.geometry()
        for other_id in index.intersects(geom.boundingBox()):
            if other_id <= fid:          # elk paar maar een keer
                continue
            other = features.get(other_id)
            if other is None:
                continue
            uri_a, uri_b = feature['typeURI'], other['typeURI']
            ernst, reden = classify(uri_a, uri_b, rules)
            if ernst == 'negeren':
                counts['negeren'] += 1   # telt kandidaat-paren, niet berekend
                continue
            try:
                common = geom.intersection(other.geometry())
            except Exception as exc:
                log(f'OVERLAP NIET BEREKEND: feature {fid} en {other_id}: {exc}', True)
                continue
            if common.isNull() or common.isEmpty():
                continue
            area = common.area()
            if area <= minimum:          # aanraking of verwaarloosbare overlap
                continue
            point = common.pointOnSurface().asPoint()
            message = (
                f'{ernst.upper()} POLYGOONOVERLAP: {identity(feature)} '
                f'({short_name(uri_a)}) en feature {other_id} ({short_name(uri_b)}), '
                f'oppervlakte={area:.3f} laageenheden2; {reden}; {coords(point)} (laag-CRS)'
            )
            log(message, True)
            report(feature, f'overlap_{ernst}', message, point)
            counts[ernst] += 1

    log(f"OVERLAP SAMENVATTING: {counts['fout']} fout(en), "
        f"{counts['waarschuwing']} waarschuwing(en), "
        f"{counts['negeren']} kandidaat-paren genegeerd volgens regels")
    return counts['fout'] + counts['waarschuwing']
