import React,{useEffect,useRef,useState} from 'react';
import 'cesium/Build/Cesium/Widgets/widgets.css';
import {nameOf} from './places.js';
import landmarks from './landmarks.json';
const symbols = {
  mountain:'M5 22 12 9l4 5 3-7 8 15Z M9 15l3 2 2-2',
  lake:'M5 13q3-4 7 0t7 0 8 0 M5 20q3-4 7 0t7 0 8 0',
  rock:'M4 23l5-8 5-1 2-6 6 2 2 8 4 5Z',
  cliff:'M4 22h8l3-12h11 M16 14h8 M15 18h5',
  temple:'M4 15q7-1 12-8 5 7 12 8Z M9 17v6m7-6v6m7-6v6 M5 24h22',
  dune:'M4 23q7-14 13-13 1 8 11 13 M6 23q8-4 11-13',
  canyon:'M5 8l6 4-2 4 6 8 M26 8l-6 5 3 4-6 7'
};
const pins = Object.fromEntries(Object.entries(symbols).map(([kind,path])=>[kind,
  'data:image/svg+xml;charset=utf-8,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><circle cx="16" cy="16" r="15" fill="#19392f" stroke="#e6c891" stroke-width="2"/><path d="'+path+'" fill="none" stroke="#fff1ca" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>')
]));
const defaultRoad='https://tile.openstreetmap.org/{z}/{x}/{y}.png';
export default function GlobeView({places,lang,selected,route,onSelect,t,atlas}){
 const host=useRef(null),viewer=useRef(null),lib=useRef(null),click=useRef(onSelect);click.current=onSelect;
 const [ready,setReady]=useState(false),[error,setError]=useState(false),[elevated,setElevated]=useState(false);
 const ids=useRef([]),line=useRef(null);
 useEffect(()=>{if(atlas===null)return;let disposed=false,v;async function boot(){try{
 window.CESIUM_BASE_URL=import.meta.env.BASE_URL+'cesium/';const C=await import('cesium');if(disposed)return;
 lib.current=C;v=new C.Viewer(host.current,{baseLayer:false,baseLayerPicker:false,geocoder:false,homeButton:false,sceneModePicker:false,navigationHelpButton:false,animation:false,timeline:false,fullscreenButton:false,infoBox:false,selectionIndicator:false,requestRenderMode:true});
 viewer.current=v;
 const earth = await C.TileMapServiceImageryProvider.fromUrl(C.buildModuleUrl('Assets/Textures/NaturalEarthII'));
 if(disposed)return;
 v.imageryLayers.addImageryProvider(earth);
 v.scene.globe.showGroundAtmosphere=true;
 const road=import.meta.env.VITE_BASEMAP_URL||defaultRoad;
 if(atlas?.national?.imagery){const a=atlas.national.imagery;v.imageryLayers.addImageryProvider(new C.UrlTemplateImageryProvider({url:a.url,minimumLevel:a.minzoom,maximumLevel:a.maxzoom,rectangle:C.Rectangle.fromDegrees(...a.bounds),credit:'NASA Earth Observatory / Blue Marble (2004)'}));}else if(import.meta.env.VITE_BASEMAP_URL) v.imageryLayers.addImageryProvider(new C.UrlTemplateImageryProvider({url:road,maximumLevel:19,credit:import.meta.env.VITE_BASEMAP_ATTRIBUTION||'© OpenStreetMap contributors'}));
 if(!atlas?.national?.imagery&&import.meta.env.VITE_IMAGERY_URL)v.imageryLayers.addImageryProvider(new C.UrlTemplateImageryProvider({url:import.meta.env.VITE_IMAGERY_URL,credit:import.meta.env.VITE_IMAGERY_ATTRIBUTION||'Satellite imagery'}));
 v.camera.setView({destination:C.Cartesian3.fromDegrees(103.7,46.8,2800000)});
 v.screenSpaceEventHandler.setInputAction(evt=>{const item=v.scene.pick(evt.position);const p=item?.id?.properties?.placeId?.getValue(v.clock.currentTime);if(p){const hit=currentPlaces.current.find(x=>x.id===p);if(hit)click.current(hit)}},C.ScreenSpaceEventType.LEFT_CLICK);
 setReady(true);
 if(import.meta.env.VITE_CESIUM_TERRAIN_URL){try{const provider=await C.CesiumTerrainProvider.fromUrl(import.meta.env.VITE_CESIUM_TERRAIN_URL);if(!disposed){v.terrainProvider=provider;setElevated(true);v.scene.requestRender()}}catch{/* explicit ellipsoid fallback */}}
 }catch{if(!disposed)setError(true)}}boot();return()=>{disposed=true;viewer.current=null;if(v&&!v.isDestroyed())v.destroy()}},[atlas]);
 const currentPlaces=useRef(places);currentPlaces.current=places;
 useEffect(()=>{if(!ready||!viewer.current)return;const v=viewer.current,C=lib.current;ids.current.forEach(id=>v.entities.removeById(id));ids.current=places.map(p=>v.entities.add({id:'poi:'+p.id,position:C.Cartesian3.fromDegrees(p.lon,p.lat),properties:{placeId:p.id},billboard:landmarks[p.id]?{image:pins[landmarks[p.id].type],width:32,height:32,heightReference:C.HeightReference.CLAMP_TO_GROUND}:undefined,point:landmarks[p.id]?undefined:{pixelSize:9,color:C.Color.fromCssColorString('#e8bb73'),outlineColor:C.Color.BLACK,outlineWidth:1,heightReference:C.HeightReference.CLAMP_TO_GROUND},label:{text:nameOf(p,lang),font:'13px sans-serif',fillColor:C.Color.WHITE,showBackground:true,backgroundColor:C.Color.fromCssColorString('#142429'),pixelOffset:new C.Cartesian2(0,-26),heightReference:C.HeightReference.CLAMP_TO_GROUND,distanceDisplayCondition:new C.DistanceDisplayCondition(0,1800000)}}).id);v.scene.requestRender()},[ready,places,lang,elevated]);
 useEffect(()=>{if(!ready||!selected)return;const C=lib.current;viewer.current.camera.flyToBoundingSphere(new C.BoundingSphere(C.Cartesian3.fromDegrees(selected.lon,selected.lat),1000),{offset:new C.HeadingPitchRange(0,C.Math.toRadians(-42),65000),duration:1.5})},[ready,selected]);
 useEffect(()=>{if(!ready)return;const v=viewer.current,C=lib.current;if(line.current)v.entities.remove(line.current);line.current=null;if(route?.coordinates?.length>1){const positions=C.Cartesian3.fromDegreesArray(route.coordinates.flat());line.current=v.entities.add({polyline:{positions,width:4,clampToGround:true,material:C.Color.fromCssColorString('#ffcc72')}});v.flyTo(line.current)}v.scene.requestRender()},[ready,route,elevated]);
 return <section className="map-shell"><div className="map" ref={host}/>{error&&<div className="map-message">{t('mapError')}</div>}<div className="map-label">MONGOLIA / {elevated?t('globe'):t('globeFlat')}</div>{ready&&<div className="map-actions"><button onClick={()=>viewer.current.camera.flyTo({destination:lib.current.Cartesian3.fromDegrees(103.7,46.8,2800000)})}>{t('reset')}</button></div>}</section>
}