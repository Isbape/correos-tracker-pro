"use strict";
const map=L.map('map',{minZoom:4,maxZoom:19,zoomSnap:.25,attributionControl:false});
const credits=L.control.attribution({prefix:'Leaflet · CartoDB / Click That Hood'}).addTo(map);
const base=L.geoJSON(provinces,{interactive:false}).addTo(map);
const osm=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
  maxZoom:19,noWrap:true,updateWhenIdle:true,keepBuffer:1,
  attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
});
const osmButton=document.getElementById('osm'),notice=document.getElementById('notice');
let wanted=false,failures=0;
function useStreets(enabled,message=''){
  wanted=enabled;
  osmButton.setAttribute('aria-pressed',String(enabled));
  notice.textContent=message;
  if(enabled){
    failures=0;
    base.setStyle({opacity:0,fillOpacity:0});
    osm.addTo(map);
    credits.setPrefix('Leaflet');
  }else{
    map.removeLayer(osm);
    credits.setPrefix('Leaflet · CartoDB / Click That Hood');
    base.setStyle({opacity:1,fillOpacity:1});
  }
}
osm.on('tileerror',()=>{if(wanted && ++failures>=1)useStreets(false,'Sin conexión al mapa · vista provincial')});
osm.on('tileload',()=>{failures=0});
osmButton.onclick=()=>useStreets(!wanted);
let started=false;
function openMap(){
  fit();
  if(!started){started=true;useStreets(true);}
}
L.control.scale({imperial:false}).addTo(map);
const names={
  hubs:'CTA y centros especiales',interzonal_estrella:'Estrella · Madrid',
  interzonal_abanico:'Abanico · Barcelona',corredor_transversal:'Corredores transversales',
  aereo_maritimo:'Aéreo y marítimo',zonal_cta_ctp:'Red zonal · CTA y CTP',
  comarcal_ur:'Furgonetas y última milla',internacional:'Internacional'
};
const layers={},controls={};
for(const [k,n] of Object.entries(names)) controls[n]=layers[k]=L.layerGroup();
layers.hubs.addTo(map);
L.control.layers({},controls,{collapsed:true}).addTo(map);
const focus=L.layerGroup().addTo(map);
map.on('overlayadd',()=>focus.eachLayer(l=>l.bringToFront?.()));
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let points=[];
function fit(){
  map.invalidateSize();
  if(!points.length) map.fitBounds(base.getBounds(),{padding:[15,15]});
  else map.fitBounds(L.latLngBounds(points),{maxZoom:9,paddingTopLeft:[106,78],paddingBottomRight:[114,65]});
}
document.getElementById('fit').onclick=fit;
document.getElementById('country').onclick=()=>map.fitBounds(base.getBounds(),{padding:[32,48]});
const colors=['#6290ca','#8d65bf','#41999a','#d28446','#8796c4','#9d6385','#377db4'];
function draw(data){
  const {centers:C,routes,aliases,plan,dark}=data;
  document.body.classList.toggle("dark",dark);
  if(map.hasLayer(osm))base.setStyle({opacity:0,fillOpacity:0});
  else base.setStyle({opacity:1,color:dark?'#4b6380':'#bccfdf',weight:1,fillColor:dark?'#243952':'#f7fafc',fillOpacity:1});
  for(const g of [...Object.values(layers),focus]) g.clearLayers();
  function line(e,g,active){
    const type=e.vehicle, state=e.state;
    const wide={trailer_nocturno:5,camion_provincial:4,avion_carga:4,buque_ro_ro:6,furgoneta_use:3,cartero_rural:2.5}[type]||3;
    const style={weight:active?wide:2,opacity:active?1:.5,
      color:active?({'confirmado':'#0aaa82','en tránsito estimado':dark?'#ffcd32':'#ed8400'}[state]||(dark?'#94bbfa':'#3976c9')):colors[Object.keys(names).indexOf(g)-1],
      dashArray:active?({'confirmado':null,'en tránsito estimado':'12 7','proyectado':'5 7','intermedio inferido':'2 6'}[state]):'6 4'};
    if(active && state==='proyectado')style.opacity=.86;
    const pts=[C[e.from].coords,C[e.to].coords];
    if(type==='avion_carga')pts.splice(1,0,[(pts[0][0]+pts[1][0])/2+.48,(pts[0][1]+pts[1][1])/2]);
    if(active)L.polyline(pts,{weight:wide+3,opacity:.75,color:dark?'#122743':'white',interactive:false}).addTo(focus);
    L.polyline(pts,style).addTo(active?focus:layers[g]).bindPopup(
      '<b>'+esc(C[e.from].name)+' → '+esc(C[e.to].name)+'</b><br>'+esc(type.replaceAll('_',' '))+
      ' · '+esc(e.corridor)+'<br>'+esc(state||'Red orientativa')+
      (e.editable_schedule?'<br>Franja configurada · '+esc(JSON.stringify(e.editable_schedule)):''));
  }
  for(const e of routes)line(e,e.layer==='ultima_milla_rural'?'comarcal_ur':e.layer,false);
  for(const e of plan.legs)line(e,'',true);

  function marker(k,selected){
    const c=C[k],seen=plan.observed.includes(k);
    const group=selected?focus:layers[['CTA','OCI','CTI','CAM','CLI','CREL'].includes(c.type)?'hubs':
      ['CP','UR','USE'].includes(c.type)?'comarcal_ur':'zonal_cta_ctp'];
    const ids=Object.keys(aliases).filter(a=>aliases[a].center===k);
    const outgoing=[...new Set(routes.filter(r=>r.from===k).map(r=>C[r.to].name))];
    const m=L.circleMarker(c.coords,{radius:selected?7:4,weight:2,color:'white',fillOpacity:1,
      fillColor:selected?(seen?'#079974':'#236ad0'):'#627c9e'}).addTo(group)
      .bindPopup('<b>'+esc(c.name)+'</b><br>'+esc(c.type)+' · '+esc(c.area)+'<br>Prefijos · '+esc(c.prefixes.join(', '))+
      '<br>'+esc(c.notes)+'<br>CODIRED · '+esc(ids.join(', ')||'Sin asignar')+'<br>Enlaces · '+esc(outgoing.join(', ')||'Fin de ruta'));
    const i=plan.nodes.indexOf(k);
    const side=({puebla:'bottom','49348':'top','50':'left','47':'top','49':'bottom'})[k]||(i%2?'left':'right');
    const off=({bottom:[0,9],top:[0,-9],left:[-9,0],right:[9,0]})[side];
    m.bindTooltip(esc(c.name.replace(/^(CTA|CTP|UR) /,'').split(' (')[0]),{permanent:selected,direction:selected?side:'auto',offset:selected?off:[0,0]});
  }
  for(const k in C) if(!plan.nodes.includes(k))marker(k,false);
  for(const k of new Set(plan.nodes))marker(k,true);
  points=plan.nodes.map(k=>C[k].coords);
  fit();
  setTimeout(fit,130);
}
new ResizeObserver(()=>map.invalidateSize()).observe(document.body.querySelector('#map'));
