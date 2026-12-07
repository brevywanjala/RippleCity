import { useEffect, useMemo, useRef, useState } from 'react';
import './city-map.css';

type Asset = {id:string; name:string; type:string; status:string; criticality:number};
type Link = {source_id:string; target_id:string; type:string; is_active:boolean};
type Point = {x:number;y:number};
type Camera = Point & {z:number};
const W=2400,H=1800,STEP=150;
const palette:Record<string,string>={healthy:'#16805a',degraded:'#bc790c',failed:'#d52e45',offline:'#687684'};
const symbol=(type:string)=>type==='Hospital'?'+':type.includes('Water')?'≈':type==='ResidentialDistrict'?'⌂':type==='TelecomTower'?'T':type==='EmergencyFacility'?'E':'ϟ';
const displayName=(name:string)=>name.replace(/\s*\[[^\]]*\]/g,'').trim();
const hash=(s:string)=>[...s].reduce((h,c)=>(Math.imul(h,31)+c.charCodeAt(0))>>>0,7);
// Every parcel, building and endpoint uses this same fictional world coordinate system.
function makeCity(nodes:Asset[]){
 const lots=Array.from({length:192},(_,i)=>({x:(i%16)*STEP+75,y:Math.floor(i/16)*STEP+75,index:i})).filter(p=>p.index%16!==7);
 const remaining=[...lots],positions=new Map<string,Point>();
 for(const n of [...nodes].sort((a,b)=>a.id.localeCompare(b.id))){const i=hash(n.id)%Math.max(remaining.length,1);const p=remaining.splice(i,1)[0];if(p)positions.set(n.id,p);else positions.set(n.id,{x:45+hash(n.id)%2300,y:45+hash(n.id+'y')%1700});}
 return {lots,positions};
}

export default function CityMap({nodes,rels,selected,onSelect,statusFor}:{nodes:Asset[];rels:Link[];selected:string;onSelect:(id:string)=>void;statusFor:(n:Asset)=>string}){
 const host=useRef<HTMLDivElement>(null),svg=useRef<SVGSVGElement>(null);
 const [size,setSize]=useState({w:700,h:520}),[camera,setCamera]=useState<Camera>({x:W/2,y:H/2,z:.25}),[mode,setMode]=useState('focus'),[expanded,setExpanded]=useState(false);
 const cam=useRef(camera),dimensions=useRef(size),selectRef=useRef(onSelect),initialized=useRef(false);
 const city=useMemo(()=>makeCity(nodes),[nodes]),nodeMap=useMemo(()=>new Map(nodes.map(n=>[n.id,n])),[nodes]);
 selectRef.current=onSelect;dimensions.current=size;
 const update=(c:Camera)=>{const v={x:Math.max(-100,Math.min(W+100,c.x)),y:Math.max(-100,Math.min(H+100,c.y)),z:Math.max(.12,Math.min(5,c.z))};cam.current=v;setCamera(v)};
 const fit=()=>update({x:W/2,y:H/2,z:Math.min(dimensions.current.w/(W+160),dimensions.current.h/(H+160))});
 useEffect(()=>{if(!host.current)return;const observer=new ResizeObserver(([entry])=>{const s={w:entry.contentRect.width,h:entry.contentRect.height};dimensions.current=s;setSize(s);if(!initialized.current){initialized.current=true;update({x:W/2,y:H/2,z:Math.min(s.w/(W+160),s.h/(H+160))});}});observer.observe(host.current);return()=>observer.disconnect()},[]);
 // Selection from the reporter/inspector moves the camera; it never moves an asset.
 const previousSelection=useRef(selected);
 useEffect(()=>{if(previousSelection.current!==selected){previousSelection.current=selected;const p=city.positions.get(selected);if(p)update({...cam.current,...p});}},[selected,city]);
 useEffect(()=>{const key=(e:KeyboardEvent)=>{if(e.key==='Escape')setExpanded(false)};window.addEventListener('keydown',key);return()=>window.removeEventListener('keydown',key)},[]);
 const zoomAt=(factor:number,p:Point)=>{const c=cam.current,s=dimensions.current,z=Math.max(.12,Math.min(5,c.z*factor));update({z,x:c.x+(p.x-s.w/2)*(1/c.z-1/z),y:c.y+(p.y-s.h/2)*(1/c.z-1/z)})};
 useEffect(()=>{
  const el=svg.current;if(!el)return;
  const points=new Map<number,Point>();let dragged=false,start:Point|null=null,tapped:string|null=null;
  const local=(e:{clientX:number;clientY:number})=>{const r=el.getBoundingClientRect();return{x:e.clientX-r.left,y:e.clientY-r.top}};
  const down=(e:PointerEvent)=>{if(e.pointerType==='mouse'&&e.button!==0)return;const p=local(e);if(!points.size){dragged=false;start=p;tapped=(e.target as Element).closest('[data-asset]')?.getAttribute('data-asset')??null;}else dragged=true;points.set(e.pointerId,p);el.setPointerCapture(e.pointerId);};
  const move=(e:PointerEvent)=>{const old=points.get(e.pointerId);if(!old)return;const before=[...points.values()],p=local(e);points.set(e.pointerId,p);const after=[...points.values()],c=cam.current,s=dimensions.current;
   if(start&&Math.hypot(p.x-start.x,p.y-start.y)>4)dragged=true;
   if(after.length===1)update({...c,x:c.x-(p.x-old.x)/c.z,y:c.y-(p.y-old.y)/c.z});
   else{const mid=(a:Point[])=>({x:(a[0].x+a[1].x)/2,y:(a[0].y+a[1].y)/2}),a=mid(before),b=mid(after),distance=(ps:Point[])=>Math.hypot(ps[1].x-ps[0].x,ps[1].y-ps[0].y),z=Math.max(.12,Math.min(5,c.z*distance(after)/Math.max(1,distance(before))));update({z,x:c.x+(a.x-s.w/2)/c.z-(b.x-s.w/2)/z,y:c.y+(a.y-s.h/2)/c.z-(b.y-s.h/2)/z});}
  };
  const up=(e:PointerEvent)=>{if(!points.has(e.pointerId))return;points.delete(e.pointerId);if(e.type==='pointerup'&&!dragged&&tapped)selectRef.current(tapped);if(!points.size){start=null;tapped=null;}else dragged=true;};
  const wheel=(e:WheelEvent)=>{e.preventDefault();const delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?dimensions.current.h:1);zoomAt(Math.exp(-Math.max(-120,Math.min(120,delta))*.004),local(e));};
  el.addEventListener('pointerdown',down);el.addEventListener('pointermove',move);el.addEventListener('pointerup',up);el.addEventListener('pointercancel',up);el.addEventListener('lostpointercapture',up);el.addEventListener('wheel',wheel,{passive:false});
  return()=>{el.removeEventListener('pointerdown',down);el.removeEventListener('pointermove',move);el.removeEventListener('pointerup',up);el.removeEventListener('pointercancel',up);el.removeEventListener('lostpointercapture',up);el.removeEventListener('wheel',wheel)};
 },[]);
 const health=(r:Link)=>{if(!r.is_active)return'offline';const states=[r.source_id,r.target_id].map(id=>nodeMap.get(id)).filter((n):n is Asset=>!!n).map(statusFor);return states.includes('FAILED')?'failed':states.some(s=>['AT_RISK','DEGRADED','RECOVERING'].includes(s))?'degraded':'healthy'};
 const links=rels.filter(r=>city.positions.has(r.source_id)&&city.positions.has(r.target_id)&&['POWERS','SUPPLIES_WATER_TO','HAS_BACKUP','CONNECTED_TO'].includes(r.type));
 const shown=mode==='none'?[]:links.filter(r=>mode==='all'||r.source_id===selected||r.target_id===selected);
 const emphasized=new Set([selected,...shown.flatMap(r=>[r.source_id,r.target_id])]);
 const screen=(p:Point)=>({x:size.w/2+(p.x-camera.x)*camera.z,y:size.h/2+(p.y-camera.y)*camera.z});
 const visible=nodes.filter(n=>{const p=city.positions.get(n.id);if(!p)return false;const s=screen(p);return s.x>-40&&s.x<size.w+40&&s.y>-40&&s.y<size.h+40});
 // Screen-space label collision rejection keeps text readable at every zoom.
 const boxes:{x:number;y:number;w:number}[]=[];const labels=new Set<string>();
 for(const n of [...visible].sort((a,b)=>Number(b.id===selected)-Number(a.id===selected)||Number(emphasized.has(b.id))-Number(emphasized.has(a.id))||b.criticality-a.criticality)){
  if(camera.z<.65&&!emphasized.has(n.id))continue;const p=screen(city.positions.get(n.id)!),w=Math.min(200,displayName(n.name).length*6+12),box={x:p.x-w/2,y:p.y+16,w};if(box.x<5||box.x+w>size.w-5||box.y>size.h-50)continue;if(boxes.some(b=>box.x<b.x+b.w+8&&box.x+w+8>b.x&&Math.abs(box.y-b.y)<25))continue;boxes.push(box);labels.add(n.id);
 }
 const detail=camera.z>=.65,close=camera.z>=1.5;
 return <div className={`city-map-shell ${expanded?'expanded':''}`}>
  <div className="city-map-toolbar"><div><b>Rippleford</b><small>Fictional city · {close?'Building':detail?'Street':'City'} view</small></div><label>Connections <select aria-label="Map connection layer" value={mode} onChange={e=>setMode(e.target.value)}><option value="focus">Selected asset</option><option value="all">All connections</option><option value="none">Hide connections</option></select></label><button onClick={()=>setExpanded(v=>!v)}>{expanded?'Close map':'Expand map'}</button></div>
  <div className="city-map-viewport" ref={host}>
   <svg ref={svg} className="city-map-svg" viewBox={`0 0 ${size.w} ${size.h}`} role="img" aria-label="Interactive fictional Rippleford map. Drag to pan, pinch or scroll to zoom." tabIndex={0} onKeyDown={e=>{const c=cam.current;if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();update({...c,x:c.x+(e.key==='ArrowLeft'?-80:e.key==='ArrowRight'?80:0)/c.z,y:c.y+(e.key==='ArrowUp'?-80:e.key==='ArrowDown'?80:0)/c.z})}else if(e.key==='+'||e.key==='=')zoomAt(1.4,{x:size.w/2,y:size.h/2});else if(e.key==='-')zoomAt(1/1.4,{x:size.w/2,y:size.h/2})}}>
    <g data-world-transform transform={`translate(${size.w/2} ${size.h/2}) scale(${camera.z}) translate(${-camera.x} ${-camera.y})`}>
     <rect x="-1000" y="-1000" width="4400" height="3800" fill="#e9eee3"/>
     <rect width={W} height={H} rx="28" fill="#eeeae1"/>
     <rect x="1065" y="-1000" width="110" height="3800" fill="#b6dce8"/>
     {city.lots.map(p=><g key={p.index}><rect x={p.x-60} y={p.y-60} width="120" height="120" rx="9" fill={p.index%11===0?'#cce2bc':'#e4e0d6'}/>{detail&&[-1,1].flatMap(dx=>[-1,1].map(dy=><rect key={`${dx}${dy}`} x={p.x+dx*40-13} y={p.y+dy*40-18} width="26" height="36" rx="2" fill="#d4cec2" stroke="#c0b9ad" strokeWidth="1"/>))}{p.index%11===0&&detail&&[0,1,2].map(i=><circle key={i} cx={p.x-46+i*40} cy={p.y-40} r="11" fill="#a2c58e"/>)}</g>)}
     {Array.from({length:17},(_,i)=><g key={`v${i}`}><path d={`M ${i*STEP} 0 V ${H}`} stroke="#c9c6bd" strokeWidth={i%4===0?22:12}/><path d={`M ${i*STEP} 0 V ${H}`} stroke={i%4===0?'#fff3cb':'#fffef9'} strokeWidth={i%4===0?18:9}/></g>)}
     {Array.from({length:13},(_,i)=><g key={`h${i}`}><path d={`M 0 ${i*STEP} H ${W}`} stroke="#c9c6bd" strokeWidth={i%3===0?22:12}/><path d={`M 0 ${i*STEP} H ${W}`} stroke={i%3===0?'#fff3cb':'#fffef9'} strokeWidth={i%3===0?18:9}/>{detail&&<text x="580" y={i*STEP-3} fontSize="11" fill="#76736b">{['Civic Avenue','Willow Street','Orchard Lane','Market Avenue'][i%4]} {i+1}</text>}</g>)}
     {!detail&&[['NORTH COMMON',450,250],['RIVERWARD',1430,250],['CIVIC QUARTER',480,850],['EAST MARKET',1810,850],['SOUTH GARDENS',480,1450],['INDUSTRIAL PARK',1770,1450]].map(([name,x,y])=><text key={name} x={x} y={y} textAnchor="middle" fontSize="38" fill="#818b7b" letterSpacing="3">{name}</text>)}
     {visible.map(n=>{const p=city.positions.get(n.id)!;return <g key={n.id} data-building={n.id} transform={`translate(${p.x} ${p.y})`}><rect x="-27" y="-22" width="58" height="49" rx="3" fill="#bdb5a8" opacity=".45"/><rect x="-30" y="-27" width="58" height="49" rx="3" fill={n.type==='Hospital'?'#f4dadb':n.type.includes('Water')?'#c1dce4':n.type.includes('station')?'#e1d3b6':'#ddd5c8'} stroke="#b9b1a4" strokeWidth="1.5"/>{close&&(n.type.includes('Water')?<><circle cx="-14" r="10" fill="#91c3d4" stroke="#fff"/><circle cx="12" r="10" fill="#91c3d4" stroke="#fff"/></>:n.type==='Hospital'?<path d="M -12 0 H 12 M 0 -12 V 12" stroke="#cf6574" strokeWidth="8"/>:<>{[-16,0,16].map(x=><rect key={x} x={x-4} y="-17" width="9" height="31" fill="#9fabae" stroke="#f5f3ee"/>)}</>)}</g>})}
     {shown.map((r,i)=>{const a=city.positions.get(r.source_id)!,b=city.positions.get(r.target_id)!,state=health(r);return <path key={`${r.source_id}-${r.target_id}-${r.type}-${i}`} data-connection={`${r.source_id}|${r.target_id}`} d={`M ${a.x} ${a.y} L ${b.x} ${b.y}`} fill="none" stroke={palette[state]} strokeWidth={mode==='all'?1.2:2.3} strokeOpacity={mode==='all'?.35:.85} strokeDasharray={state==='offline'?'4 5':state==='degraded'?'8 4':undefined} vectorEffect="non-scaling-stroke"><title>{r.source_id} → {r.target_id}: {r.type.replaceAll('_',' ')} · {state}</title></path>})}
     {visible.filter(n=>detail||emphasized.has(n.id)||['Hospital','Substation','PowerStation'].includes(n.type)||statusFor(n)!=='OPERATIONAL').map(n=>{const p=city.positions.get(n.id)!,status=statusFor(n),color=status==='FAILED'?palette.failed:['DEGRADED','AT_RISK'].includes(status)?palette.degraded:palette.healthy;return <g key={n.id} data-asset={n.id} transform={`translate(${p.x} ${p.y}) scale(${1/camera.z})`} role="button" tabIndex={0} aria-label={`${n.id}: ${n.name}, ${status}`} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(n.id)}}} className="city-asset"><title>{n.name} ({n.id}) · {status}</title><circle r={n.id===selected?15:11} fill="white" stroke={n.id===selected?'#276aaf':'#d1d8da'} strokeWidth={n.id===selected?3:1}/><text textAnchor="middle" y="4" fontSize="16" fill="#385566" fontWeight="700">{symbol(n.type)}</text><circle cx="8" cy="-8" r="4" fill={color} stroke="white" strokeWidth="1.5"/>{labels.has(n.id)&&<text className="city-asset-label" y="30" textAnchor="middle">{n.name.length>28?n.name.slice(0,26)+'…':n.name}</text>}</g>})}
    </g>
   </svg>
   <div className="city-camera-controls"><button aria-label="Zoom in" onClick={()=>zoomAt(1.5,{x:size.w/2,y:size.h/2})}>+</button><button aria-label="Zoom out" onClick={()=>zoomAt(1/1.5,{x:size.w/2,y:size.h/2})}>−</button><button onClick={fit}>Fit city</button><button onClick={()=>{const p=city.positions.get(selected);if(p)update({...p,z:2})}}>Find asset</button></div>
   <div className="city-map-key">{Object.entries(palette).map(([name,color])=><span key={name}><i style={{background:color}}/>{name}</span>)}</div>
   <div className="city-map-help">Drag to move · Pinch / scroll to zoom · {shown.length} of {links.length} links shown</div>
  </div>
 </div>;
}
