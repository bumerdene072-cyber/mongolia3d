import {places as seeds} from './places.js';
export async function loadCatalog(){let source=[],reviewed=[],hidden=[];try{const r=await fetch('/data/catalog.json');if(r.ok&&r.headers.get('content-type')?.includes('json'))source=(await r.json()).places||[]}catch{}try{const r=await fetch('/api/catalog');if(r.ok){const j=await r.json();reviewed=j.places||[];hidden=j.hidden||[]}}catch{}return [...new Map([...seeds,...source,...reviewed].map(p=>[p.id,p])).values()].filter(p=>!hidden.includes(p.id))}
export const categories=['all','nature','heritage','city','region','stay','service'];
