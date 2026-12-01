import './geography.css'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Minus, Plus, Scan } from 'lucide-react'
import { apiRequest } from '../../api/client'
import type { MapAsset } from '../../api/territoryTypes'
import { useAccountIntelligence } from '../../hooks/useAccountIntelligence'

export interface MapMarker { id:string; name:string; latitude:number; longitude:number; value:number; tone?:string }
export interface MapConnection { id:string; source:[number,number]; target:[number,number]; label:string; nature:'observed'|'inferred'|'structural' }
type Boundary={type:'FeatureCollection';features:Array<{geometry:{type:'Polygon'|'MultiPolygon';coordinates:number[][][]|number[][][][]}}>}
const project=([longitude,latitude]:number[])=>[40+(longitude-66)*22,15+(39-latitude)*21]

function boundaryPath(data:Boundary) {
  if(data.type!=='FeatureCollection')throw new Error('Invalid boundary collection')
  return data.features.map(f=>{
    if(!['Polygon','MultiPolygon'].includes(f.geometry.type))throw new Error('Unsupported boundary')
    const polygons=f.geometry.type==='Polygon'?[f.geometry.coordinates as number[][][]]:f.geometry.coordinates as number[][][][]
    return polygons.map(p=>p.map(r=>r.map((xy,i)=>{
      if(xy.length<2||!xy.every(Number.isFinite))throw new Error('Invalid coordinate')
      const [x,y]=project(xy);return (i?'L':'M')+x.toFixed(2)+' '+y.toFixed(2)
    }).join('')+'Z').join('')).join('')
  }).join('')
}

export default function IndiaMap({asset,markers,selected,onSelect,metricLabel='accounts',compact=false,connections=[],onConnectionSelect}:{
  asset:MapAsset;markers:MapMarker[];selected?:string;onSelect?:(id:string)=>void;metricLabel?:string;compact?:boolean;
  connections?:MapConnection[];onConnectionSelect?:(id:string)=>void
}) {
  const load=useCallback((signal:AbortSignal)=>apiRequest<Boundary>(asset.url||'/territories/map',signal),[asset.url])
  const boundary=useAccountIntelligence('boundary:'+asset.url,asset.available,load)
  const path=useMemo(()=>{try{return boundary.data?boundaryPath(boundary.data):null}catch{return null}},[boundary.data])
  const [view,setView]=useState({x:0,y:0,k:1})
  const pan=useRef<{x:number;y:number;originX:number;originY:number}|null>(null)
  const svg=useRef<SVGSVGElement>(null)
  const zoom=useCallback((factor:number)=>setView(v=>{const k=Math.max(.75,Math.min(8,v.k*factor));return{x:450-(450-v.x)*k/v.k,y:380-(380-v.y)*k/v.k,k}}),[])
  useEffect(()=>{
    const node=svg.current
    if(!node)return
    const wheel=(e:WheelEvent)=>{e.preventDefault();zoom(e.deltaY<0?1.12:1/1.12)}
    node.addEventListener('wheel',wheel,{passive:false});return()=>node.removeEventListener('wheel',wheel)
  },[zoom])
  const grouped=useMemo(()=>{
    const groups=new Map<string,{x:number;y:number;markers:MapMarker[]}>()
    for(const m of markers){
      if(!Number.isFinite(m.latitude)||!Number.isFinite(m.longitude)||m.longitude<66||m.longitude>100||m.latitude<5||m.latitude>39)continue
      const key=`${m.longitude}:${m.latitude}`
      if(!groups.has(key)){const[x,y]=project([m.longitude,m.latitude]);groups.set(key,{x,y,markers:[]})}
      if(!groups.get(key)!.markers.some(x=>x.id===m.id))groups.get(key)!.markers.push(m)
    }
    return [...groups.values()]
  },[markers])
  const maximum=Math.max(1,...grouped.map(g=>g.markers.reduce((a,m)=>a+m.value,0)))
  return <section className={`india-map ${compact?'compact':''}`} aria-label="India geographic reference map">
    <div className="map-tools"><span><i/> {metricLabel.toUpperCase()}</span><div>
      <button aria-label="Zoom in map" onClick={()=>zoom(1.3)}><Plus size={15}/></button>
      <button aria-label="Zoom out map" onClick={()=>zoom(1/1.3)}><Minus size={15}/></button>
      <button aria-label="Fit India view" onClick={()=>setView({x:0,y:0,k:1})}><Scan size={15}/></button>
    </div></div>
    <svg ref={svg} viewBox="0 0 900 760" role="group" tabIndex={0} aria-label="Interactive India city atlas; drag to pan, scroll to zoom, arrows to pan, plus/minus to zoom, zero to reset"
      onKeyDown={e=>{if(e.target!==e.currentTarget)return;const moves:Record<string,[number,number]>={ArrowLeft:[25,0],ArrowRight:[-25,0],ArrowUp:[0,25],ArrowDown:[0,-25]};if(moves[e.key]){e.preventDefault();const[x,y]=moves[e.key];setView(v=>({...v,x:v.x+x,y:v.y+y}))}else if(e.key==='+'||e.key==='=')zoom(1.3);else if(e.key==='-')zoom(1/1.3);else if(e.key==='0')setView({x:0,y:0,k:1})}}
      onPointerDown={e=>{if((e.target as Element).closest('[data-marker],[data-connection]'))return;e.currentTarget.setPointerCapture(e.pointerId);pan.current={x:e.clientX,y:e.clientY,originX:view.x,originY:view.y}}}
      onPointerMove={e=>{if(!pan.current)return;const r=e.currentTarget.getBoundingClientRect();setView(v=>({...v,x:pan.current!.originX+(e.clientX-pan.current!.x)*900/r.width,y:pan.current!.originY+(e.clientY-pan.current!.y)*760/r.height}))}}
      onPointerUp={()=>{pan.current=null}} onPointerCancel={()=>{pan.current=null}}>
      <defs><radialGradient id="atlas-glow"><stop stopColor="#e2e8f0" stopOpacity=".45"/><stop offset="1" stopColor="#f8fafc" stopOpacity="0"/></radialGradient></defs>
      <rect width="900" height="760" fill="url(#atlas-glow)"/>
      <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`}>
        {[10,20,30].map(lat=><g key={lat}><path d={`M40 ${project([66,lat])[1]}H788`} className="map-grid"/><text x="48" y={project([66,lat])[1]-5} className="map-axis">{lat}° N</text></g>)}
        {[70,80,90].map(lon=><g key={lon}><path d={`M${project([lon,39])[0]} 15V729`} className="map-grid"/><text x={project([lon,6])[0]+5} y="720" className="map-axis">{lon}° E</text></g>)}
        {path&&<path d={path} className="india-outline" fillRule="evenodd" data-testid="official-india-outline"/>}
        {path&&<text x="390" y="330" className="map-country-label">I N D I A</text>}
        {connections.map(c=>{const[a,b]=[project(c.source),project(c.target)];return <path key={c.id} data-connection="true" d={`M${a[0]} ${a[1]}L${b[0]} ${b[1]}`} className={`map-relationship ${c.nature}`} role="button" tabIndex={0} aria-label={c.label} onClick={()=>onConnectionSelect?.(c.id)} onKeyDown={e=>{if(e.key==='Enter')onConnectionSelect?.(c.id)}}><title>{c.label} · stored relationship, not a route</title></path>})}
        {grouped.map((g,i)=>{const value=g.markers.reduce((a,m)=>a+m.value,0);const chosen=g.markers.some(m=>m.id===selected);const radius=5+Math.sqrt(Math.max(0,value)/maximum)*12;const name=g.markers.map(m=>m.name).join(' / ');return <g key={`${g.x}:${g.y}`} data-marker="true" className={`city-marker ${chosen?'selected':''} ${g.markers[0].tone||'teal'}`} transform={`translate(${g.x} ${g.y})`} role="button" tabIndex={0} aria-label={`${name}: ${value} ${metricLabel}`} aria-pressed={chosen} onClick={()=>onSelect?.(g.markers[0].id)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect?.(g.markers[0].id)}}}>
          <title>{name}: {value} {metricLabel}. Shared city reference; not a facility.</title><circle r={radius+8} className="city-halo"/><circle r={radius} className="city-core"/><circle r="2" fill="#eaffff"/>
          {(chosen||compact||i%3===0)&&<text x={radius+6} y="4" className="city-label">{g.markers[0].name}</text>}
        </g>})}
      </g>
    </svg>
    {!asset.available||boundary.error||boundary.data&&!path?<div className="map-availability" role="status"><strong>National outline unavailable</strong><span>{asset.available?'The local map could not be loaded. City and regional exploration still works.':asset.reason}</span>{asset.available&&<button onClick={boundary.retry}>Retry map asset</button>}</div>:boundary.loading?<div className="map-availability" role="status">Loading official local outline…</div>:null}
    {!grouped.length&&<p className="map-empty">No supported India coordinates in this selection. Unmapped records remain in the explorer.</p>}
    <div className="map-legend"><span><i className="legend-dot"/> Marker size follows {metricLabel}; zero has a minimum visible radius.</span><span>Shared coordinates are grouped · no proximity-based relationships</span></div>
    <footer className="map-attribution">{path?'Source: Survey of India, Government of India · Local noncommercial reference':'City reference plane · no substitute national boundary'}<br/>City points: Wikidata CC0 / stored references · no state polygons · equirectangular display</footer>
  </section>
}
