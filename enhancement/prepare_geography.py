"""Offline preparation from verified source downloads; never invent boundary geometry.

See docs/GEOGRAPHIC_DATA_SOURCES.md for download URLs and restricted map terms.
This optional preparation step needs requirements-geo.txt; demo generation does not.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]

# Curated facts, not claims about companies. IDs below are Wikidata city items.
CITIES = [
    ('Bengaluru','Q1355','Karnataka','29','Bengaluru Urban','Electronics and general engineering','dgt-strive',[30,31]),
    ('Mysuru','Q10086','Karnataka','29','Mysuru','General industrial activity','dgt-strive',[35]),
    ('Pune','Q1538','Maharashtra','27','Pune','Engineering and allied products','pib-msme',[0]),
    ('Nashik','Q200235','Maharashtra','27','Nashik','Engineering','pib-engineering',[1]),
    ('Chennai','Q1352','Tamil Nadu','33','Chennai','Industrial estates and apparel','dgt-strive',[67,68,69]),
    ('Coimbatore','Q9885','Tamil Nadu','33','Coimbatore','Industrial infrastructure','dgt-strive',[70]),
    ('Hosur','Q297967','Tamil Nadu','33','Krishnagiri','Engineering','pib-engineering',[2]),
    ('Hyderabad','Q1361','Telangana','36','Hyderabad','General industrial activity','dgt-strive',[80,81,83]),
    ('Ahmedabad','Q1070','Gujarat','24','Ahmedabad','Industrial estates and pharmaceuticals','dgt-strive',[1,2,3]),
    ('Vadodara','Q11909','Gujarat','24','Vadodara','Industrial estate activity','dgt-strive',[12]),
    ('Rajkot','Q11854','Gujarat','24','Rajkot','Pumps and foundries','pib-msme',[0]),
    ('Surat','Q4629','Gujarat','24','Surat','Jewellery manufacturing','dgt-strive',[11]),
    ('Noida','Q278204','Uttar Pradesh','9','Gautam Buddha Nagar','Industrial and electronics activity','gbnagar',[0]),
    ('Gurugram','Q238508','Haryana','6','Gurugram','Industrial estate activity in the wider district','dgt-strive',[16]),
    ('Faridabad','Q200663','Haryana','6','Faridabad','General industrial activity','dgt-strive',[13,14,15]),
    ('Ludhiana','Q200123','Punjab','3','Ludhiana','Oil expeller manufacturing','pib-msme',[0]),
    ('Jaipur','Q66485','Rajasthan','8','Jaipur','Gems and jewellery','rajasthan-gems',[0]),
    ('Kolkata','Q1348','West Bengal','19','Kolkata','Leather products','dgt-strive',[89]),
    ('Indore','Q66616','Madhya Pradesh','23','Indore','General industry and pharmaceuticals','dgt-strive',[45,46]),
]


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=True)+'\n', encoding='utf-8')


def prepare(downloads, output, references=None):
    import shapefile
    import shapely
    from shapely.geometry import shape, mapping, Point
    from pyproj import CRS, Transformer
    output.mkdir(parents=True, exist_ok=True)
    raw = output/'restricted-soi'
    raw.mkdir(exist_ok=True)
    for name in ('soi-outline.zip','soi-notice.pdf'):
        if (downloads/name).resolve()!=(raw/name).resolve():
            shutil.copyfile(downloads/name, raw/name)
    z = zipfile.ZipFile(raw/'soi-outline.zip')
    stem = 'OUTLINE_OF_INDIA_SHP/OUTLINE_OF_INDIA'
    reader = shapefile.Reader(**{ext:io.BytesIO(z.read(stem+'.'+ext)) for ext in ('shp','shx','dbf')})
    wkt = z.read(stem+'.prj').decode()
    (raw/'source-crs.wkt').write_text(wkt)
    transformer = Transformer.from_crs(CRS.from_wkt(wkt), CRS.from_epsg(4326), always_xy=True)
    features = []
    point_count = 0
    source_parts = 0
    for row in reader.iterShapeRecords():
        geometry = shape(row.shape.__geo_interface__)
        if not geometry.is_valid:
            raise ValueError('Source geometry invalid; do not silently repair official boundaries')
        source_parts += len(geometry.geoms) if geometry.geom_type=='MultiPolygon' else 1
        point_count += len(row.shape.points)
        # Vectorized transform preserves every vertex, ring and polygon. No simplification.
        converted = shapely.transform(geometry, transformer.transform, interleaved=False)
        if not converted.is_valid:
            raise ValueError('Transformed geometry invalid')
        features.append({'type':'Feature','id':'IN','properties':{
            'country_code':'IN','name':'India','source':'Survey of India, Government of India',
            'source_code':row.record.as_dict()['CODE'],'license':'SOI specified noncommercial purposes only; see soi-notice.pdf',
            'coordinate_order':'longitude, latitude','geometry_scope':'national outline; no state polygons'},
            'geometry':mapping(converted)})
    geojson={'type':'FeatureCollection','features':features}
    target=raw/'india-outline.geojson'
    target.write_text(json.dumps(geojson,separators=(',',':'))+'\n',encoding='utf8')
    write(output/'boundary-validation.json',{
        'source_url':'https://surveyofindia.gov.in/documents/OUTLINE_OF_INDIA_SHP.zip',
        'source_zip_sha256':hashlib.sha256((raw/'soi-outline.zip').read_bytes()).hexdigest(),
        'geojson_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
        'features':len(features),'vertices':point_count,'polygon_parts':source_parts,
        'source_crs_wkt':wkt,'target_crs':'EPSG:4326 (RFC 7946 longitude,latitude)',
        'valid_before':True,'valid_after':True,'simplification':'none','geometry_repair':'none',
        'bounds':list(converted.bounds),'state_ut_polygons_available':False,
        'metadata_creation_date':'2024-12-10 (embedded XML); zip members 2024-12-16; publication date unspecified',
        'notice_scale':'1:15 million; public-awareness page separately says 1:16 million',
        'redistribution':'Restricted local educational/internal demo asset. Not an open commercial map license.'})
    references=references or ROOT/'data/geography'
    if (downloads/'wikidata-cities.json').exists():
        entities=json.loads((downloads/'wikidata-cities.json').read_text())['entities']
        entities.update(json.loads((downloads/'wikidata-bengaluru.json').read_text())['entities'])
    else:
        # Delivered CC0 extracts are sufficient to rebuild without a live API.
        extracts=json.loads((references/'coordinate-source-extracts.json').read_text())
        entities={qid:{'lastrevid':row['lastrevid'],'labels':row['labels'],
            'claims':{'P625':row['coordinate_candidates'],'P17':row['country_claims'],
                      'P131':row['administrative_claims']}} for qid,row in extracts.items()}
    if (downloads/'lgd-state-rows.json').exists():
        states=json.loads((downloads/'lgd-state-rows.json').read_text())
    else:
        states=[[str(i+1),row['lgd_state_code'],row['name'],'',row['type']]
            for i,row in enumerate(json.loads((references/'states-ut.json').read_text())['states'])]
    write(output/'states-ut.json',{'source_id':'lgd-states','retrieved_at':'2026-11-28',
        'scheme':'Local Government Directory State/UT code (not GST or Census codes)',
        'states':[{'lgd_state_code':r[1],'name':r[2],'type':r[4]} for r in states]})
    state_names={r[1]:r[2] for r in states}
    cities=[]
    coordinate_extracts={}
    for name,qid,state,code,district,context,context_source,rows in CITIES:
        assert state_names[code].casefold()==state.casefold()
        entity=entities[qid]
        candidates=[x for x in entity['claims']['P625'] if x['rank']!='deprecated']
        preferred=[x for x in candidates if x['rank']=='preferred']
        # For equal-ranked alternatives choose the coarsest city point, not a site.
        chosen=max(preferred or candidates,key=lambda x:x['mainsnak']['datavalue']['value']['precision'])
        coordinate=chosen['mainsnak']['datavalue']['value']
        assert coordinate['globe']=='http://www.wikidata.org/entity/Q2'
        assert any(x['mainsnak'].get('datavalue',{}).get('value',{}).get('id')=='Q668' for x in entity['claims']['P17'])
        key='IN-CITY-'+qid
        cities.append({'geo_id':key,'country_code':'IN','city':name,'state':state,'lgd_state_code':code,
            'district':district,'lgd_district_code':None,'local_government_code':None,
            'district_code_status':'not verified; no guessed LGD/Census crosswalk',
            'latitude':coordinate['latitude'],'longitude':coordinate['longitude'],
            'coordinate_precision_degrees':coordinate['precision'],
            'coordinate_type':'city representative point; not a surveyed centre or facility',
            'coordinate_source_id':'wikidata','wikidata_item':qid,'wikidata_revision':entity['lastrevid'],
            'coordinate_statement_id':chosen['id'],'coordinate_source':'https://www.wikidata.org/wiki/'+qid,
            'coordinate_license':'CC0-1.0','retrieved_at':'2026-11-28',
            'administrative_source_id':'lgd-states','district_source_id':context_source,
            'industrial_context':context,'context_source_id':context_source,'context_rows':rows,
            'synthetic_assignment_policy':'Companies use shared city markers; no street address or real premises claim.'})
        coordinate_extracts[qid]={'lastrevid':entity['lastrevid'],'coordinate_candidates':candidates,
            'country_claims':entity['claims']['P17'],'administrative_claims':entity['claims'].get('P131',[]),
            'labels':entity.get('labels',{}),'chosen_statement':chosen['id']}
    write(output/'cities.json',{'version':'phase3.5-2026-11-28','cities':cities})
    write(output/'coordinate-source-extracts.json',coordinate_extracts)
    write(output/'cities.geojson',{'type':'FeatureCollection','features':[
        {'type':'Feature','id':x['geo_id'],'geometry':{'type':'Point','coordinates':[x['longitude'],x['latitude']]},
         'properties':x} for x in cities]})
    covered=sum(converted.covers(Point(x['longitude'],x['latitude'])) for x in cities)
    if covered!=len(cities):raise ValueError('A curated city lies outside the official outline')
    validation=json.loads((output/'boundary-validation.json').read_text())
    validation.update(curated_city_points_covered=covered,curated_city_points_tested=len(cities))
    write(output/'boundary-validation.json',validation)
    print(json.dumps({'cities':len(cities),'states_ut':len(states),'outline_vertices':point_count,'outline_bytes':target.stat().st_size}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--downloads',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=ROOT/'data/geography')
    parser.add_argument('--references',type=Path,default=ROOT/'data/geography')
    args=parser.parse_args()
    prepare(args.downloads,args.output,args.references)
