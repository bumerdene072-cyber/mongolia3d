import {nameOf} from '../../src/places.js';
import {getCatalog} from './platform.js';import {locales} from '../../src/i18n.js';import {groupDays} from '../../src/trip.js';
export async function generateGuide(request,env,json){
 if(request.method!=='POST')return json({error:'method_not_allowed'},405);
 if(!env.OPENAI_API_KEY||!env.AI_MODEL)return json({error:'ai_not_configured'},503);
 try{
 const raw=await request.text();if(raw.length>16000)return json({error:'too_large'},413);
 const {locale,days,ids,km,seconds}=JSON.parse(raw);const places=await getCatalog(request,env);
 if(!Object.hasOwn(locales,locale)||!Number.isInteger(days)||days<1||days>30||!Array.isArray(ids)||ids.length<2||ids.length>20||new Set(ids).size!==ids.length||!ids.every(id=>places.some(p=>p.id===id))||!Number.isFinite(km)||km<=0||km>50000||!Number.isFinite(seconds)||seconds<=0||seconds>8640000)return json({error:'invalid_trip'},400);
 const stops=ids.map(id=>places.find(p=>p.id===id));const groups=groupDays(stops,days).map(d=>({day:d.day,stops:d.stops.map(p=>({name:nameOf(p,locale),category:p.category,approximateLocation:p.approximate!==false}))}));
 const input={language:locales[locale],requestedDays:days,groups,clientReportedRoute:{km,seconds}};
 const r=await fetch('https://api.openai.com/v1/responses',{method:'POST',headers:{Authorization:'Bearer '+env.OPENAI_API_KEY,'Content-Type':'application/json'},body:JSON.stringify({model:env.AI_MODEL,instructions:'Write a concise travel preparation guide in the requested language. Use only the supplied stops in their given order. Route totals are client-reported, not verified here. Do not invent roads, driving times per day, accommodation, prices, opening hours, access, weather, availability, facts, bookings, or other destinations. Explain that stops are approximate and day groupings are not a feasibility guarantee. Include practical verification and safety reminders; plain text only.',input:JSON.stringify(input),max_output_tokens:1100,store:false}),signal:AbortSignal.timeout(40000)});
 if(!r.ok)return json({error:'ai_unavailable'},502);
 const data=await r.json();const guide=data.output?.flatMap(o=>o.content||[]).filter(c=>c.type==='output_text').map(c=>c.text).join('\n');
 if(!guide)return json({error:'empty_guide'},502);return json({guide:guide.slice(0,10000),draft:true});
 }catch{return json({error:'ai_unavailable'},502)}
}