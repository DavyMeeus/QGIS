"""Regels voor overlappende polygonen, op basis van typeURI.

Deze module bevat geen QGIS-code, zodat ze los getest kan worden.

Ernst per combinatie van typeURI's:
- "fout":          overlap is niet toegestaan.
- "waarschuwing":  overlap kan correct zijn, maar moet gecontroleerd worden
                   (bijvoorbeeld verhardingen op een kruising van wegsegmenten).
- "negeren":       overlap is toegestaan en wordt niet gemeld.

Een regel kan verwijzen naar:
- een groepsnaam uit "groepen" (bv. "verhardingen");
- een volledige typeURI;
- de korte naam na '#' in de typeURI.

De eerste passende regel wint. Zonder passende regel gelden de
standaardwaarden voor gelijke of verschillende typeURI's.
"""
import json
from pathlib import Path

ERNST = ('fout', 'waarschuwing', 'negeren')
RULES_FILE = Path(__file__).resolve().parents[1] / 'config' / 'overlap_rules.json'


def short_name(uri):
    """Korte naam van een typeURI, bv. '...#Bestrating' -> 'Bestrating'."""
    return str(uri).strip().rsplit('#', 1)[-1]


def load_rules(path=RULES_FILE):
    """Lees en controleer het regelbestand. Fouten geven een duidelijke melding."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    for key in ('standaard_zelfde_type', 'standaard_ander_type'):
        if data.get(key) not in ERNST:
            raise ValueError(f"overlap_rules.json: '{key}' moet een van {ERNST} zijn")
    for number, rule in enumerate(data.get('regels', []), 1):
        if not rule.get('a') or not rule.get('b'):
            raise ValueError(f"overlap_rules.json: regel {number} mist 'a' of 'b'")
        if rule.get('ernst') not in ERNST:
            raise ValueError(f"overlap_rules.json: regel {number} heeft ongeldige ernst")
    data.setdefault('groepen', {})
    data.setdefault('min_oppervlakte', 0.0)
    return data


def _labels(uri, groups):
    """Alle namen waarmee een typeURI in een regel kan voorkomen."""
    full, short = str(uri).strip(), short_name(uri)
    labels = {full, short}
    for name, members in groups.items():
        if full in members or short in members:
            labels.add(name)
    return labels


def classify(uri_a, uri_b, rules):
    """Geef (ernst, reden) voor een overlap tussen twee typeURI's."""
    la = _labels(uri_a, rules['groepen'])
    lb = _labels(uri_b, rules['groepen'])
    for rule in rules.get('regels', []):
        a, b = rule['a'], rule['b']
        if (a in la and b in lb) or (a in lb and b in la):
            return rule['ernst'], rule.get('reden', '')
    if str(uri_a).strip() == str(uri_b).strip():
        return rules['standaard_zelfde_type'], 'standaardregel: zelfde typeURI'
    return rules['standaard_ander_type'], 'standaardregel: verschillende typeURI'
