"""Prepare an opt-in, local-only SOI display derivative without altering its source.

This is a rendering aid for the specified internal/educational demonstration,
not permission to distribute or deploy SOI geometry. The ignored output stays
outside frontend/public and the application bundle. See the delivered notice.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
from time import perf_counter
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT / 'data/geography/restricted-soi'
NOTICE_URL = 'https://surveyofindia.gov.in/documents/ibd-vectorformat.pdf'
SOURCE_URL = 'https://surveyofindia.gov.in/documents/OUTLINE_OF_INDIA_SHP.zip'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(output, tolerance):
    import numpy as np
    import shapefile
    import shapely
    from shapely.geometry import shape, mapping, Point
    from shapely.strtree import STRtree
    from pyproj import CRS, Transformer

    output = output.resolve()
    if output == SOURCE_ROOT or SOURCE_ROOT not in output.parents:
        raise ValueError('Display output must remain within the restricted SOI directory')
    if output.is_symlink() or any(p.is_symlink() for p in output.parents):
        raise ValueError('Symlink output paths are refused')
    target = output / 'india-outline-display.geojson'
    report_path = output / 'display-validation.json'
    if target.exists() or report_path.exists():
        raise FileExistsError('Choose a new ignored display directory; existing outputs are never replaced')
    original = SOURCE_ROOT / 'india-outline.geojson'
    source_zip = SOURCE_ROOT / 'soi-outline.zip'
    hashes_before = {p.name: sha(p) for p in (original, source_zip, SOURCE_ROOT / 'soi-notice.pdf')}
    benchmarks = {}
    start = perf_counter()
    original_bytes = original.read_bytes()
    benchmarks['original_read_ms'] = (perf_counter() - start) * 1000
    start = perf_counter()
    original_json = json.loads(original_bytes)
    benchmarks['original_json_parse_ms'] = (perf_counter() - start) * 1000
    assert original_json['type'] == 'FeatureCollection'
    archive = zipfile.ZipFile(source_zip)
    stem = 'OUTLINE_OF_INDIA_SHP/OUTLINE_OF_INDIA'
    reader = shapefile.Reader(**{extension: io.BytesIO(archive.read(stem + '.' + extension))
                                for extension in ('shp', 'shx', 'dbf')})
    if len(reader) != 1:
        raise ValueError('Review changed official source feature structure before preparing display geometry')
    source = shape(reader.shape(0).__geo_interface__)
    if source.geom_type != 'MultiPolygon' or not source.is_valid:
        raise ValueError('Source must be a valid MultiPolygon; no automatic geometry repair permitted')
    source_crs = CRS.from_wkt(archive.read(stem + '.prj').decode())
    start = perf_counter()
    display = shapely.simplify(source, tolerance, preserve_topology=True)
    benchmarks['topology_preserving_simplification_ms'] = (perf_counter() - start) * 1000
    source_parts = len(source.geoms)
    display_parts = len(display.geoms)
    source_holes = sum(len(part.interiors) for part in source.geoms)
    display_holes = sum(len(part.interiors) for part in display.geoms)
    if not display.is_valid or display_parts != source_parts or display_holes != source_holes:
        raise ValueError('Reject simplification that changes validity, polygon/island parts or holes')

    def segments(geometry):
        pairs = []
        for polygon in geometry.geoms:
            for ring in [polygon.exterior, *polygon.interiors]:
                points = np.asarray(ring.coords)
                pairs.append(np.stack([points[:-1], points[1:]], axis=1))
        return shapely.linestrings(np.concatenate(pairs))

    def maximum_vertex_distance(a, b):
        # Exact nearest segment distance for every vertex. This is the symmetric
        # discrete (vertex-sampled) Hausdorff measure, not a surveyed accuracy.
        tree = STRtree(segments(b))
        _, distances = tree.query_nearest(shapely.points(shapely.get_coordinates(a)),
                                          return_distance=True, all_matches=False)
        return float(np.max(distances))

    start = perf_counter()
    source_to_display = maximum_vertex_distance(source, display)
    display_to_source = maximum_vertex_distance(display, source)
    benchmarks['full_vertex_deviation_validation_ms'] = (perf_counter() - start) * 1000
    # The topology-preserving simplifier's parameter is not an independently
    # verified Hausdorff guarantee for closed rings. Bound the measured result
    # separately rather than asserting the nominal parameter is the deviation.
    if max(source_to_display, display_to_source) > 200:
        raise ValueError('Display geometry exceeds the independent 200 m vertex-deviation budget')
    transform = Transformer.from_crs(source_crs, CRS.from_epsg(4326), always_xy=True)
    converted = shapely.transform(display, transform.transform, interleaved=False)
    if not converted.is_valid:
        raise ValueError('Reject invalid reprojection; no repair or boundary edits permitted')
    cities = json.loads((ROOT / 'data/geography/cities.json').read_text())['cities']
    covered = sum(converted.covers(Point(city['longitude'], city['latitude'])) for city in cities)
    if covered != len(cities):
        raise ValueError('A verified city falls outside the display outline')
    feature = {
        'type': 'Feature', 'id': 'IN',
        'properties': {
            'country_code': 'IN', 'name': 'India',
            'source': 'Survey of India, Government of India',
            'source_url': SOURCE_URL, 'notice_url': NOTICE_URL,
            'usage': 'Local internal/educational noncommercial display only; no public redistribution grant asserted',
            'display_tolerance_metres': tolerance,
            'source_geometry_unchanged': True, 'state_ut_polygons': False,
        },
        'geometry': mapping(converted),
    }
    content = (json.dumps({'type': 'FeatureCollection', 'features': [feature]}, separators=(',', ':')) + '\n').encode()
    start = perf_counter()
    json.loads(content)
    benchmarks['display_json_parse_ms'] = (perf_counter() - start) * 1000
    output.mkdir(parents=True, exist_ok=True)
    with target.open('xb') as stream:
        stream.write(content)
    result = {
        'source_url': SOURCE_URL, 'notice_url': NOTICE_URL,
        'attribution': 'Source: Survey of India, Government of India',
        'usage': 'Opt-in local internal/educational noncommercial rendering; excluded from public repository/bundle/deployment',
        'rights_limit': 'The notice does not establish a general derivative or public redistribution licence. No such permission is asserted.',
        'method': 'GEOS/Shapely Douglas-Peucker simplification with preserve_topology=True in original metre-based LCC WGS84, followed by always_xy EPSG:4326 conversion',
        'tolerance_metres': tolerance,
        'source_vertices': len(shapely.get_coordinates(source)),
        'display_vertices': len(shapely.get_coordinates(display)),
        'source_polygon_parts': source_parts, 'display_polygon_parts': display_parts,
        'source_holes': source_holes, 'display_holes': display_holes,
        'valid_source': source.is_valid, 'valid_display_projected': display.is_valid,
        'valid_display_geojson': converted.is_valid,
        'signed_area_change_percent': 100 * (display.area - source.area) / source.area,
        'source_to_display_maximum_vertex_distance_metres': source_to_display,
        'display_to_source_maximum_vertex_distance_metres': display_to_source,
        'symmetric_discrete_hausdorff_metres': max(source_to_display, display_to_source),
        'maximum_accepted_vertex_deviation_metres': 200,
        'deviation_measure_note': 'Every source and display boundary vertex tested against nearest segments; this is discrete Hausdorff, not a surveyed positional-accuracy claim.',
        'coordinate_order': 'longitude, latitude', 'crs': 'EPSG:4326',
        'source_crs_wkt': source_crs.to_wkt(),
        'source_bytes': len(original_bytes), 'display_bytes': len(content),
        'source_file_hashes': hashes_before,
        'display_geojson_sha256': sha(target), 'benchmarks': benchmarks,
        'curated_city_points_covered': covered,
        'manual_geometry_edits': False, 'geometry_repair': False,
        'state_ut_polygons_available': False,
    }
    assert all(sha(SOURCE_ROOT / name) == digest for name, digest in hashes_before.items())
    with report_path.open('x', encoding='utf8') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({key: result[key] for key in ('source_vertices', 'display_vertices', 'display_bytes',
                                                 'symmetric_discrete_hausdorff_metres', 'signed_area_change_percent')}))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local-noncommercial', action='store_true', required=True,
                        help='Explicitly limit this preparation to the permitted local internal/educational demo')
    parser.add_argument('--tolerance-metres', type=float, default=100)
    parser.add_argument('--output', type=Path, default=SOURCE_ROOT / 'local-display')
    args = parser.parse_args()
    if not 0 < args.tolerance_metres <= 250:
        parser.error('Use a conservative positive tolerance of at most 250 metres')
    prepare(args.output, args.tolerance_metres)
