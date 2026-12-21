"""GeoJSON naar GeoPackage | QGIS 4+ | GDAL/OGR

DOEL
----
Zet een GeoJSON FeatureCollection om naar een GeoPackage (.gpkg).
De uitvoer wordt opgesplitst per typeURI en geometriesoort.

SNEL STARTEN (in de Python-omgeving van QGIS)
------------------------------------------------
    from geojson_naar_gpkg_qgis4 import convert
    resultaat = convert(
        r"C:/data/assets.geojson",
        r"C:/data/assets.gpkg",
        target_crs="EPSG:31370",  # Optioneel: zonder dit blijft bron-CRS behouden
    )
    print(resultaat)  # Lijst van (laagnaam, aantal geschreven records)

BELANGRIJKE AFSPRAKEN
---------------------
* Point, LineString en Polygon blijven afzonderlijke geometrieen.
* MultiPoint, MultiLineString en MultiPolygon worden per onderdeel gesplitst.
  Elk onderdeel krijgt een eigen GeoPackage-record met dezelfde attributen.
* geometry: null wordt een record in een niet-ruimtelijke *_none-tabel.
* Een lege geometrie (bijv. MultiPolygon zonder onderdelen) blijft als
  record met NULL-geometrie in de laag van haar oorspronkelijke soort.
  Zo gaan attributen en eventuele relatieverwijzingen niet verloren.
* assetId.identificator is verplicht, maar mag meerdere keren voorkomen.
* geojson_id wordt niet als attribuut overgenomen.
* Originele veldnamen, ook dotnotatie (bv. assetId.identificator), blijven
  behouden. Alleen gereserveerde GeoPackage/SQLite-namen of botsingen
  krijgen een veilige alternatieve naam.
* Alle andere attribuutwaarden worden tekst; ontbrekende/NULL-waarden
  blijven SQL NULL. gpkg_fid is een technische, unieke GeoPackage-sleutel.
* Relatievelden blijven behouden, maar er worden GEEN formele
  foreign-keyrelaties tussen tabellen aangemaakt.
* Standaard wordt EPSG:4326 verondersteld als er geen CRS vermeld is.
  Controleer die aanname voor de gebruikte brondata.
* De conversie schrijft eerst een tijdelijk bestand in de doelmap en
  vervangt pas na succes het opgegeven doelbestand.

ONDERHOUD / WEGWIJZER
---------------------
1. family / layer_label: classificatie en naamgeving.
2. _has_z / _crs_name / _geometry_type: geometrie- en CRS-hulpfuncties.
3. _parts: opsplitsen van Multi-geometrieen, behoud van lege records.
4. detect_crs: apart hulpmiddel om het bron-CRS te lezen.
5. convert: volledige conversie, van validatie tot GeoPackage-opslag.

VEREISTEN EN BEPERKINGEN
-----------------------
* Uitvoeren met Python waarin `from osgeo import ogr, osr` werkt.
* De code gebruikt geen PyQt5/Qt5 en is daardoor niet rechtstreeks
  afhankelijk van de Qt-migratie in QGIS 4.
* De GDAL/OGR-conversie moet nog met echte bronbestanden in de beoogde
  QGIS 4-installatie getest worden; compatibiliteit is niet gegarandeerd.
* Ondersteunt alleen FeatureCollection en de zes genoemde GeoJSON-typen.
* De bron wordt volledig in het geheugen ingelezen.
"""

import json
import os
import re
import tempfile
from collections import OrderedDict
from urllib.parse import unquote


def family(geometry):
    """Geef point/line/polygon/none terug voor een GeoJSON-geometrie."""
    if geometry is None:
        return 'none'
    if not isinstance(geometry, dict):
        raise ValueError('Geometrie moet een object of null zijn')
    kinds = {
        'Point': 'point', 'MultiPoint': 'point',
        'LineString': 'line', 'MultiLineString': 'line',
        'Polygon': 'polygon', 'MultiPolygon': 'polygon',
    }
    kind = kinds.get(geometry.get('type'))
    if kind is None:
        raise ValueError('Niet ondersteund geometrietype: %s' % geometry.get('type'))
    return kind


def layer_label(uri):
    """Maak van het laatste URI-deel een leesbare basis voor een laagnaam."""
    uri = str(uri or '').strip()
    label = unquote(uri.rsplit('#', 1)[-1].rstrip('/').rsplit('/', 1)[-1])
    label = re.sub(r'[^\w]+', '_', label, flags=re.UNICODE).strip('_')
    return label or 'Onbekend'


def _has_z(coords):
    """Zoek recursief naar een derde coordinaat (Z) in GeoJSON-coordinaten."""
    if not isinstance(coords, (list, tuple)) or not coords:
        return False
    if isinstance(coords[0], (int, float)):
        return len(coords) >= 3
    return any(_has_z(c) for c in coords)


def _crs_name(obj):
    """Lees een eventuele (legacy) GeoJSON-CRS-vermelding uit."""
    if not isinstance(obj, dict):
        return None
    crs = obj.get('crs')
    if isinstance(crs, dict):
        return (crs.get('properties') or {}).get('name')
    return None


def _geometry_type(ogr, kind, z):
    """Kies het ENKELVOUDIGE OGR-uitvoertype, eventueel met Z."""
    base = {
        'point': ogr.wkbPoint, 'line': ogr.wkbLineString,
        'polygon': ogr.wkbPolygon, 'none': ogr.wkbNone,
    }[kind]
    if z and kind != 'none':
        return {
            'point': ogr.wkbPoint25D, 'line': ogr.wkbLineString25D,
            'polygon': ogr.wkbPolygon25D,
        }[kind]
    return base


def _parts(ogr, source_geometry, kind, z):
    """Geef zelfstandige geometrieonderdelen terug; None betekent NULL-geometrie.

    Clone() is nodig: een GeometryRef hoort bij de oorspronkelijke geometrie.
    Een lege Multi of leeg onderdeel wordt niet weggegooid.
    """
    if kind == 'none':
        return [None]
    clean = {k: v for k, v in source_geometry.items() if k != 'crs'}
    geom = ogr.CreateGeometryFromJson(json.dumps(clean, ensure_ascii=False))
    if geom is None:
        raise ValueError('Kan geometrie niet lezen')
    flat = ogr.GT_Flatten(geom.GetGeometryType())
    singles = {'point': ogr.wkbPoint, 'line': ogr.wkbLineString,
               'polygon': ogr.wkbPolygon}
    multis = {'point': ogr.wkbMultiPoint, 'line': ogr.wkbMultiLineString,
              'polygon': ogr.wkbMultiPolygon}
    if flat == multis[kind]:
        if geom.GetGeometryCount() == 0:
            return [None]  # Bewaar het assetrecord met NULL-geometrie
        result = []
        for i in range(geom.GetGeometryCount()):
            ref = geom.GetGeometryRef(i)
            if ref is None:
                raise ValueError('Ontbrekend geometrieonderdeel %d' % i)
            result.append(ref.Clone())
    elif flat == singles[kind]:
        result = [geom.Clone()]
    else:
        raise ValueError('Onverwacht OGR-geometrietype: %s' % geom.GetGeometryName())
    preserved = []
    for part in result:
        if part.IsEmpty():
            preserved.append(None)  # Leeg onderdeel blijft als attribuutrecord bestaan
        else:
            part.Set3D(bool(z))
            preserved.append(part)
    return preserved


def detect_crs(input_path):
    """Bepaal bron-CRS; weiger meerdere verschillende CRS-vermeldingen."""
    with open(input_path, 'r', encoding='utf-8-sig') as handle:
        source = json.load(handle)
    if not isinstance(source, dict) or not isinstance(source.get('features'), list):
        raise ValueError('Invoer moet een GeoJSON FeatureCollection zijn')
    names = set()
    top = _crs_name(source)
    if top:
        names.add(top)
    for feature in source['features']:
        name = _crs_name(feature.get('geometry'))
        if name:
            names.add(name)
    if len(names) > 1:
        raise ValueError('Meerdere bronprojecties gevonden: ' + ', '.join(sorted(names)))
    return next(iter(names), 'EPSG:4326')


def _as_text(value):
    """Zet waarden om naar tekst; de aanroeper slaat None over (SQL NULL)."""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return str(value).lower()
    return str(value)


def convert(input_path, output_path, progress=None, target_crs=None):
    """Converteer GeoJSON naar GeoPackage en geef aantallen per laag terug.

    Args:
        input_path: Pad naar bestaande GeoJSON FeatureCollection.
        output_path: Pad naar GeoPackage; bestaand bestand wordt vervangen.
        progress: Optionele callback progress(verwerkt, totaal). Telt
            oorspronkelijke GeoJSON-features, niet opgesplitste onderdelen.
        target_crs: Optioneel CRS, bijv. 'EPSG:31370'.

    Returns:
        Lijst met (laagnaam, aantal daadwerkelijk geschreven records).

    Raises:
        ValueError: Ongeldige invoer, CRS of ontbrekende asset-ID.
        RuntimeError: Problemen met geometrieconversie of schrijven.
    """
    from osgeo import ogr, osr

    input_path = os.path.abspath(input_path)
    output_path = os.path.abspath(output_path)
    if input_path == output_path:
        raise ValueError('Invoer- en uitvoerbestand mogen niet hetzelfde zijn')
    if not os.path.isfile(input_path):
        raise ValueError('GeoJSON-bestand bestaat niet')
    if not os.path.isdir(os.path.dirname(output_path)):
        raise ValueError('Doelmap bestaat niet: ' + os.path.dirname(output_path))
    with open(input_path, 'r', encoding='utf-8-sig') as handle:
        source = json.load(handle)
    if not isinstance(source, dict) or source.get('type') != 'FeatureCollection' or not isinstance(source.get('features'), list):
        raise ValueError('Invoer moet een GeoJSON FeatureCollection zijn')
    features = source['features']
    if not features:
        raise ValueError('GeoJSON bevat geen features')

    # =====
    # STAP 1 - Valideer en groepeer bronfeatures per (typeURI, geometriesoort).
    # =====
    groups = OrderedDict()
    crs_values = set()
    top = _crs_name(source)
    if top:
        crs_values.add(top)
    for idx, feature in enumerate(features, 1):
        if not isinstance(feature, dict) or feature.get('type') != 'Feature':
            raise ValueError('Object %d is geen GeoJSON Feature' % idx)
        props = feature.get('properties')
        if props is None:
            props = {}
        if not isinstance(props, dict):
            raise ValueError('properties moet een object zijn in feature %d' % idx)
        asset_id = props.get('assetId.identificator')
        if asset_id is None or str(asset_id).strip() == '':
            raise ValueError('assetId.identificator ontbreekt in feature %d' % idx)
        geom = feature.get('geometry')
        kind = family(geom)
        uri = props.get('typeURI')
        if uri is None:
            uri = props.get('typeUri')
        key = (str(uri or ''), kind)
        group = groups.setdefault(key, {'features': [], 'fields': OrderedDict(), 'z': False})
        group['features'].append((idx, feature))
        for field in props:
            if str(field).lower() != 'geojson_id':
                group['fields'][str(field)] = True
        if kind != 'none':
            group['z'] |= _has_z(geom.get('coordinates'))
        crs = _crs_name(geom)
        if crs:
            crs_values.add(crs)
    if len(crs_values) > 1:
        raise ValueError('Meerdere coördinaatstelsels gevonden: %s' % ', '.join(sorted(crs_values)))
    crs_name = next(iter(crs_values), 'EPSG:4326')
    
    # =====
    # STAP 2 - Stel bron- en doelprojectie in (traditionele GIS-asvolgorde).
    # =====
    source_srs = osr.SpatialReference()
    if source_srs.SetFromUserInput(crs_name) != 0:
        raise ValueError('Onbekend broncoördinaatstelsel: ' + crs_name)
    target_srs = osr.SpatialReference()
    if target_srs.SetFromUserInput(target_crs or crs_name) != 0:
        raise ValueError('Ongeldig doelcoördinaatstelsel: ' + str(target_crs))
    for ref in (source_srs, target_srs):
        if hasattr(ref, 'SetAxisMappingStrategy'):
            ref.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    transformer = None if source_srs.IsSame(target_srs) else osr.CoordinateTransformation(source_srs, target_srs)

    # =====
    # STAP 3 - Bepaal unieke laagnamen; vermijd interne SQLite/GPKG-namen.
    # =====
    used_layers = set()
    names = {}
    for key in groups:
        base = layer_label(key[0]) + '_' + key[1]
        if base.casefold().startswith(('gpkg_', 'sqlite_')):
            base = 'bron_' + base
        candidate = base
        suffix = 2
        while candidate.casefold() in used_layers or candidate.casefold().startswith('gpkg_') or candidate.casefold().startswith('sqlite_'):
            candidate = '%s_%d' % (base, suffix)
            suffix += 1
        used_layers.add(candidate.casefold())
        names[key] = candidate

    # =====
    # STAP 4 - Schrijf atomair via tijdelijk bestand in dezelfde doelmap.
    # =====
    fd, temporary = tempfile.mkstemp(prefix='.typeuri_', suffix='.gpkg', dir=os.path.dirname(output_path))
    os.close(fd)
    os.unlink(temporary)
    dataset = None
    counts = OrderedDict()
    try:
        driver = ogr.GetDriverByName('GPKG')
        if driver is None:
            raise RuntimeError('GDAL GeoPackage-driver ontbreekt')
        dataset = driver.CreateDataSource(temporary)
        if dataset is None:
            raise RuntimeError('Kan tijdelijk GeoPackage niet maken')
        done = 0
        
        # =====
        # STAP 5 - Maak elke uitvoerlaag met de juiste geometriesoort.
        # =====
        for key, group in groups.items():
            kind = key[1]
            name = names[key]
            layer = dataset.CreateLayer(
                name, target_srs if kind != 'none' else None,
                _geometry_type(ogr, kind, group['z']),
                options=['FID=gpkg_fid', 'GEOMETRY_NAME=geom'],
            )
            if layer is None:
                raise RuntimeError('Kan laag niet maken: ' + name)
            # Attribuutnamen kunnen botsen met gpkg_fid/geom of elkaar.
            # Puntnotatie blijft behouden, bijvoorbeeld assetId.identificator.
            # Hernoem uitsluitend bij technische GPKG/SQLite-naamconflicten.
            field_names = {}
            used_fields = {'gpkg_fid', 'geom'}
            for original in group['fields']:
                candidate = original
                if candidate.casefold() in used_fields or candidate.casefold().startswith('sqlite_'):
                    candidate = 'bron_' + candidate
                base = candidate
                n = 2
                while candidate.casefold() in used_fields or candidate.casefold().startswith('sqlite_'):
                    candidate = '%s_%d' % (base, n)
                    n += 1
                used_fields.add(candidate.casefold())
                field_names[original] = candidate
                if layer.CreateField(ogr.FieldDefn(candidate, ogr.OFTString)) != 0:
                    raise RuntimeError('Kan veld niet maken: ' + candidate)
            definition = layer.GetLayerDefn()
            counts[key] = 0
            
            # =====
            # STAP 6 - Splits geometrieen en schrijf ELK onderdeel als record.
            # =====
            for idx, item in group['features']:
                props = item.get('properties') or {}
                try:
                    # Ook None wordt als een record met NULL-geometrie geschreven.
                    parts = _parts(ogr, item.get('geometry'), kind, group['z'])
                    for part in parts:
                        record = ogr.Feature(definition)
                        for original, target in field_names.items():
                            value = props.get(original)
                            if value is not None:
                                record.SetField(target, _as_text(value))
                        if part is not None:
                            if transformer is not None and part.Transform(transformer) != 0:
                                raise ValueError('Herprojecteren van geometrie mislukt')
                            if record.SetGeometry(part) != 0:
                                raise RuntimeError('Kan geometrie niet koppelen')
                        if layer.CreateFeature(record) != 0:
                            raise RuntimeError('Kan feature niet schrijven')
                        counts[key] += 1
                        record = None
                except Exception as exc:
                    raise RuntimeError('Fout bij GeoJSON-feature %d in laag %s: %s' % (idx, name, exc)) from exc
                # Voortgang telt originele features; counts telt GPKG-records.
                done += 1
                if progress is not None:
                    progress(done, len(features))
            layer = None
        dataset = None
        
        # =====
        # STAP 7 - Pas na een geslaagde conversie het doelbestand vervangen.
        # =====
        os.replace(temporary, output_path)
    except Exception:
        dataset = None
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
    return [(names[key], counts[key]) for key in groups]
