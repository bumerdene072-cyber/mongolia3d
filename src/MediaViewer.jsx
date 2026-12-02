import React, {useEffect, useRef, useState} from 'react';
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

function disposeObject(root) {
  root?.traverse(object => {
    object.geometry?.dispose();
    const materials = Array.isArray(object.material) ? object.material : [object.material];
    for (const material of materials.filter(Boolean)) {
      for (const value of Object.values(material)) if (value?.isTexture) value.dispose();
      material.dispose();
    }
  });
}

function Stage({asset,t}) {
  const host = useRef(null), reset = useRef(null);
  const [status,setStatus] = useState('loading');
  useEffect(() => {
    const node = host.current;
    let renderer, controls, scene, observer, disposed = false;
    setStatus('loading');
    const fail = () => { if (!disposed) setStatus('failed'); };
    try {
      const panorama = asset.kind === 'panorama';
      renderer = new THREE.WebGLRenderer({antialias:true, alpha:true});
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
      node.appendChild(renderer.domElement);
      scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(panorama ? 75 : 40, 1, .01, 500);
      camera.position.set(...(panorama ? [0,0,.01] : [3.4,2.1,3.4]));
      controls = new OrbitControls(camera,renderer.domElement);
      controls.enablePan = false;
      controls.enableZoom = !panorama;
      controls.minDistance = panorama ? .01 : 1;
      controls.maxDistance = panorama ? .01 : 14;
      if (panorama) controls.rotateSpeed = -.5;
      const draw = () => { if (!disposed) renderer.render(scene,camera); };
      controls.addEventListener('change',draw);
      controls.saveState();
      reset.current = () => { controls.reset(); draw(); };
      observer = new ResizeObserver(() => {
        const {clientWidth:w,clientHeight:h} = node;
        if (!w || !h) return;
        renderer.setSize(w,h,false);
        camera.aspect = w/h;
        camera.updateProjectionMatrix();
        draw();
      });
      observer.observe(node);
      if (panorama) {
        new THREE.TextureLoader().load(asset.url, texture => {
          if (disposed) {texture.dispose(); return;}
          texture.colorSpace = THREE.SRGBColorSpace;
          const sphere = new THREE.SphereGeometry(50,64,40);
          sphere.scale(-1,1,1);
          scene.add(new THREE.Mesh(sphere,new THREE.MeshBasicMaterial({map:texture})));
          draw(); setStatus('ready');
        },undefined,fail);
      } else {
        scene.add(new THREE.HemisphereLight(0xfff5dd,0x889c9a,1.8));
        const key = new THREE.DirectionalLight(0xffebc9,2.3);
        key.position.set(4,6,3); scene.add(key);
        const rim = new THREE.DirectionalLight(0xc1e4ed,1.4);
        rim.position.set(-4,3,-3); scene.add(rim);
        new GLTFLoader().load(asset.url, gltf => {
          if (disposed) {disposeObject(gltf.scene); return;}
          const bounds = new THREE.Box3().setFromObject(gltf.scene);
          const size = bounds.getSize(new THREE.Vector3());
          const group = new THREE.Group();
          group.add(gltf.scene);
          gltf.scene.position.sub(bounds.getCenter(new THREE.Vector3()));
          group.scale.setScalar(2.6/Math.max(size.x,size.y,size.z,.0001));
          scene.add(group); draw(); setStatus('ready');
        },undefined,fail);
      }
    } catch { fail(); }
    return () => {
      disposed = true; reset.current = null;
      observer?.disconnect(); controls?.dispose(); disposeObject(scene);
      renderer?.dispose(); renderer?.domElement.remove();
    };
  },[asset.kind,asset.url]);
  return <div className="scene-stage">
    <div className="scene-surface" ref={host}/>
    {status !== 'ready' && <span role="status" className="scene-status">{t(status)}</span>}
    {status === 'ready' && <button className="scene-reset" onClick={()=>reset.current?.()}>{t('reset')}</button>}
  </div>;
}

export default function MediaViewer({asset,t,title}) {
  const dialog = useRef(null);
  const [expanded,setExpanded] = useState(false);
  const mode = asset.kind === 'panorama' ? '360°' : '3D';
  const credit = <small>{asset.attribution} · {asset.license} · <a href={asset.source} rel="noreferrer" target="_blank">{t('sourceName')}</a></small>;
  if (asset.kind === 'image') return <div className="media-card"><img src={asset.url} alt={title || asset.attribution} loading="lazy"/>{credit}</div>;
  return <div className="media-card scene-card">
    <div className="scene-heading"><strong>{title || mode}</strong><button aria-haspopup="dialog" onClick={()=>{dialog.current.showModal();setExpanded(true);}}>{t('details')} ↗</button></div>
    {!expanded && <Stage asset={asset} t={t}/>}
    {credit}
    <dialog ref={dialog} className="scene-dialog" aria-label={title || mode} onClose={()=>setExpanded(false)}>
      <div className="scene-heading"><strong>{title || mode}</strong><button onClick={()=>dialog.current.close()}>{t('close')} ×</button></div>
      {expanded && <Stage asset={asset} t={t}/>}
      {credit}
    </dialog>
  </div>;
}
