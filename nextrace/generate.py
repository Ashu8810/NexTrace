"""Generate fictional business data. No real contacts, GSTINs or phone numbers."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

AS_OF = '2026-11-26T00:00:00+00:00'
BASE = datetime.fromisoformat(AS_OF)

def ago(days, minutes=0):
    return (BASE - timedelta(days=days) + timedelta(minutes=minutes)).isoformat(timespec='seconds')

CITIES = [('Bengaluru','Bengaluru Urban','Karnataka','560001'),
          ('Chennai','Chennai','Tamil Nadu','600001'),
          ('Hyderabad','Hyderabad','Telangana','500001'),
          ('Pune','Pune','Maharashtra','411001'),
          ('Mumbai','Mumbai City','Maharashtra','400001'),
          ('New Delhi','New Delhi','Delhi','110001'),
          ('Coimbatore','Coimbatore','Tamil Nadu','641001'),
          ('Ahmedabad','Ahmedabad','Gujarat','380001')]
CATALOGUE = [
 ('Robotics','6-axis educational robot arm',950000,{'payload_kg':2,'reach_mm':500,'interface':'RS485'}),
 ('Industrial automation','24V PLC controller',185000,{'inputs':16,'outputs':8,'protocol':'Modbus TCP'}),
 ('Electronic components','32-bit development board',180000,{'cpu':'Cortex M4','logic_v':3.3}),
 ('Sensors','Industrial inductive proximity sensor',85000,{'range_mm':8,'supply_v':'6-36','output':'NPN','rating':'IP67'}),
 ('Motors','NEMA23 stepper motor',240000,{'torque_nm':2.2,'current_a':3,'step_deg':1.8}),
 ('Controllers','48V brushless motor driver',460000,{'peak_current_a':30,'interface':'CAN'}),
 ('Drones','Quadrotor flight controller',790000,{'imu':'dual','outputs':8,'voltage_v':5}),
 ('3D printing','Direct-drive extrusion kit',375000,{'filament_mm':1.75,'max_temperature_c':300}),
 ('Power systems','24V 10A industrial power supply',290000,{'output_v':24,'current_a':10,'mount':'DIN rail'})]
INDUSTRIES = ['Robotics','Industrial automation','Electronics manufacturing','Automotive components',
              'Drone technology','Warehousing and logistics','3D printing']
NEEDS = {'Robotics':[0,3,4,5], 'Industrial automation':[1,3,4,8],
         'Electronics manufacturing':[2,3,8], 'Automotive components':[1,3,4],
         'Drone technology':[6,5,8], 'Warehousing and logistics':[1,3,0], '3D printing':[7,4,8]}

def generate(path):
    data = {'label':'ALL RECORDS SYNTHETIC; fictional companies and invalid identifiers',
            'as_of':AS_OF, 'companies':[], 'records':[], 'products':[], 'orders':[], 'sessions':[], 'signals':[], 'labels':[]}
    prefixes = ['RoboTech Industries','Asterline Controls','Copperwing Electronics','Torquevale Components',
                'Skyloom Drone Systems','Bayfield Warehouse Systems','Layerforge Printing','Meadow Circuit Works',
                'Rivetpath Automation','Cloudspindle Robotics','Prismrail Devices','Northgear Manufacturing',
                'Aerovale Systems','Dockvine Logistics','Printcove Labs','Amberloop Electronics',
                'Servofern Robotics','Voltmeadow Controls','Boardcrest Manufacturing','Axlebrook Components',
                'Rotorcove Drones','Storehaven Logistics','Stratavale Printing','Fluxgrove Instruments']
    for i, name in enumerate(prefixes):
        city,district,state,pin = CITIES[i % 8]
        industry = INDUSTRIES[i % 7]
        code=f'C{i:02}'
        gst=f'SYNTH-GST-{i:04}'
        data['companies'].append(dict(code=code,legal_name=name+' Pvt Ltd',industry=industry,
            description=f'Fictional {industry.lower()} business for the NexTrace demonstration.',
            website=f'https://company-{i}.example', company_size='50-200', city=city,district=district,state=state,pin_code=pin))
        record=dict(key=code+'-anchor',company=code,raw_name=name+' Pvt Ltd',raw_gstin=gst,
                    raw_email=f'procurement@company-{i}.example',raw_phone=f'SYNTH-PHONE-{i:04}',
                    raw_address=f'Synthetic industrial estate unit {i+1}',pin_code=pin,source_id=1,observed_at=ago(180))
        data['records'].append(record)
        duplicate={**record,'key':code+'-fragment','company':None,'raw_name':name.upper()+' PRIVATE LIMITED',
                   'source_id':2,'raw_email':f'sales@company-{i}.example','observed_at':ago(10)}
        if i == 0:
            duplicate['raw_name']='Robo Tech Industries'
            duplicate['raw_email']='sales@robotech-alias.example'
            duplicate['raw_phone']='SYNTH-OLD-PHONE-0000'
            duplicate['raw_address']='Synthetic old office, moved'
        data['records'].append(duplicate)
        data['labels'].append(dict(a=record['key'],b=duplicate['key'],same=True,scenario='Name variants, changed contact or address'))
        cats=NEEDS[industry]
        if i < 16:
            for j in range(3+i%4):
                items=[]
                for line,p in enumerate(cats[:2]):
                    items.append(dict(product=p,quantity=2+(i+j)%6,unit_price_paise=CATALOGUE[p][2],discount_paise=0))
                data['orders'].append(dict(key=f'ORD-{i:02}-{j:02}',record=duplicate['key'] if j%2 else record['key'],
                    company=code,order_date=ago(140-j*25-i),status='cancelled' if j==0 and i==3 else 'fulfilled',items=items))
        for j in range(4):
            product=cats[(j+1)%len(cats)]
            data['sessions'].append(dict(key=f'WEB-{i:02}-{j}',company=code,contact=True,
                started_at=ago(2+j),ended_at=ago(2+j,12),
                events=[dict(key='search',product=product,event_type='search',event_time=ago(2+j,1),search_query=CATALOGUE[product][1]),
                        dict(key='view',product=product,event_type='view',event_time=ago(2+j,3)),
                        dict(key='intent',product=product,event_type='quote_request' if j==0 else 'add_to_cart',event_time=ago(2+j,8))]))
        kind=['project','tender','hiring','import_export','news','website_update'][i%6]
        category=CATALOGUE[cats[1]][0]
        titles=['Warehouse automation project','Industrial sensor tender','Hiring automation engineers',
                'Component import requirement','Drone operations expansion','Growing electronics production']
        data['signals'].append(dict(key=f'SIG-{i}',company=code,source_id=3,signal_type=kind,
            title='SYNTHETIC '+titles[i%6],description=f'Fictional {category} requirement for a simulated business activity.',
            category=category,published_at=ago(8+i),discovered_at=ago(3),last_seen=ago(1),confidence=.85,relevance=.9,status='active'))
    # A conflicting claim and independent corroboration remain separate evidence rows.
    data['signals'].append({**data['signals'][0],'key':'SIG-CONFLICT','source_id':4,
        'title':'SYNTHETIC project reportedly paused','description':'Fictional source disputes project activity.',
        'confidence':.65,'status':'conflicting'})
    # Four ambiguous fragments must stay unresolved.
    extras=[('similar-false','RoboTech Instruments Pvt Ltd','SYNTH-GST-9999','robot-other.example','560001'),
            ('shared-pin','Unrelated Machine Services',None,'generic-mail.example','560001'),
            ('thin','Robo',None,'generic-mail.example',None),
            ('conflict','RoboTech Industries','SYNTH-GST-OTHER','company-0.example','560001')]
    for key,name,gst,domain,pin in extras:
        data['records'].append(dict(key=key,company=None,raw_name=name,raw_gstin=gst,raw_email='office@'+domain,
            raw_phone=None,raw_address=None,pin_code=pin,source_id=2,observed_at=ago(1)))
        data['labels'].append(dict(a='C00-anchor',b=key,same=False,scenario=key))
    # Distinct canonical companies with near-identical names and generic mail.
    data['records'][2]['raw_name']='RoboTech Industrial Services'
    data['records'][3]['raw_name']='RoboTech Industrial Services Pvt Ltd'
    data['records'][2]['raw_email']='purchasing@generic-mail.example'
    data['records'][3]['raw_email']='sales@generic-mail.example'
    data['labels'].append(dict(a='C00-anchor',b='C01-anchor',same=False,scenario='Similar real-world names, different GSTIN'))
    data['labels'].append(dict(a='C01-anchor',b='C08-anchor',same=False,scenario='Unrelated companies share geography'))
    for j in range(8):
        data['sessions'].append(dict(key=f'ANON-{j}',company=None,contact=False,started_at=ago(1),ended_at=ago(1,5),
            events=[dict(key='view',product=3,event_type='view',event_time=ago(1,2))]))
    # Replayed source payloads test idempotency instead of inflating revenue or interest.
    data['orders'].append(data['orders'][0].copy())
    data['sessions'].append(data['sessions'][0].copy())
    data['products']=[dict(sku=f'SYN-{i:03}',name=n,category=c,unit_price_paise=p,
                           specifications=spec,hsn_code='8501' if c=='Motors' else None,
                           description=f'Synthetic catalogue entry. {n}',brand='NexDemo')
                      for i,(c,n,p,spec) in enumerate(CATALOGUE)]
    Path(path).write_text(json.dumps(data,indent=2))
    return data
