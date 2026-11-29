import './geography.css'
import { lazy, Suspense, useCallback } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { getTerritoryMetadata } from '../../api/territoryIntelligence'
import type { Location } from '../../api/accountTypes'
import { useAccountIntelligence } from '../../hooks/useAccountIntelligence'
import { Resource } from '../account/Shared'
import { LoadingState } from '../Feedback'
import { label } from '../../lib/format'
const IndiaMap=lazy(()=>import('./IndiaMap'))

export default function AccountLocationMap({companyId,asOf,active,locations}:{companyId:string;asOf:string;active:boolean;locations:Location[]}) {
  const navigate=useNavigate()
  const load=useCallback((signal:AbortSignal)=>getTerritoryMetadata({as_of:asOf},signal),[asOf])
  const result=useAccountIntelligence(`account-geography:${companyId}:${asOf}`,active,load)
  const territory=(city?:string|null)=>'/territory?'+new URLSearchParams({as_of:asOf,...(city?{city_id:city}:{})})
  return <section className="panel account-location-map" data-testid="account-location-map"><div className="geo-mini-heading"><div><h2>Account geography</h2><p>Stored location types and shared city references. No verified factory position is implied.</p></div><Link to={territory()}>Open Territory Atlas ↗</Link></div>
    <Resource result={result}>{data=>{
      // Reuse the brief's public locations. Metadata supplies only regional
      // references and map availability; no extra account-section request.
      const places=locations.map(l=>{
        const city=l.city&&l.state?data.cities.find(c=>c.id.startsWith('IN-CITY-')&&c.city?.toLowerCase()===l.city?.toLowerCase()&&c.state?.toLowerCase()===l.state?.toLowerCase()&&c.country.toLowerCase()===l.country.toLowerCase()):undefined
        const stored=l.latitude!=null&&l.longitude!=null&&Number.isFinite(l.latitude)&&Number.isFinite(l.longitude)&&Math.abs(l.latitude)<=90&&Math.abs(l.longitude)<=180
        const latitude=stored?l.latitude:city?.latitude??null,longitude=stored?l.longitude:city?.longitude??null
        const sameReference=latitude===city?.latitude&&longitude===city?.longitude
        return{...l,location_id:String(l.id),city_id:city?.city_id,latitude,longitude,
          coordinate_basis:latitude!=null&&longitude!=null?'city / stored reference':'unavailable',
          coordinate_precision_degrees:sameReference?city?.coordinate_precision_degrees:null}
      })
      return <><Suspense fallback={<LoadingState message="Opening location map…"/>}><IndiaMap asset={data.map_asset} compact metricLabel="location records" markers={places.flatMap(l=>l.latitude!=null&&l.longitude!=null?[{id:l.location_id,name:l.city||'Unknown city',latitude:l.latitude,longitude:l.longitude,value:1}]:[])} onSelect={id=>{const place=places.find(l=>l.location_id===id);if(place)navigate(territory(place.city_id))}}/></Suspense>
      <div className="geo-mini-locations">{places.map(l=><span key={l.location_id}>{l.city||'Unknown city'} · {label(l.address_type)}{l.is_primary?' · stored primary':''} · {l.coordinate_basis==='unavailable'?'coordinates unavailable':'city / stored reference'}
        {l.latitude!=null&&l.longitude!=null&&<small>{l.latitude.toFixed(4)}°, {l.longitude.toFixed(4)}° · {l.coordinate_precision_degrees!=null?`${l.coordinate_precision_degrees}° source encoding, not positional accuracy`:'precision not verified'}</small>}
        <Link to={territory(l.city_id)}>Explore region ↗</Link></span>)}</div>
      {!places.length&&<p>No stored locations or coordinates are available for this account.</p>}</>}}
    </Resource>
  </section>
}
