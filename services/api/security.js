// No visitor identifiers, secrets, emails, or request bodies are written to logs.
const MAX=50_000;
const costly=new Set(['/api/guide','/api/route','/api/weather']);
const auth=new Set(['/api/auth/signup','/api/auth/login']);
const writes=new Set(['POST','PATCH','PUT','DELETE']);
export async function protect(request,env){
 const u=new URL(request.url),method=request.method,path=u.pathname;
 if(!path.startsWith('/api/'))return null;
 const fail=(error,status)=>Response.json({error},{status,headers:{'Cache-Control':'no-store'}});
 if(writes.has(method)){
  const origin=request.headers.get('Origin');
  if(origin&&origin!==u.origin)return fail('cross_origin_write',403);
  if(request.headers.get('Sec-Fetch-Site')==='cross-site')return fail('cross_origin_write',403);
  const len=request.headers.get('Content-Length');
  if(len!==null&&(!/^\d+$/.test(len)||Number(len)>MAX))return fail('too_large',413);
  if(!request.headers.get('Content-Type')?.toLowerCase().startsWith('application/json'))return fail('json_required',415);
 }
 const limiter=auth.has(path)?env.AUTH_LIMIT:costly.has(path)?env.EXPENSIVE_LIMIT:env.API_LIMIT;
 if(limiter){
  const ip=request.headers.get('CF-Connecting-IP')||'unknown';
  const r=await limiter.limit({key:ip});if(!r.success)return fail('rate_limited',429);
 }else if((auth.has(path)||path==='/api/guide')&&env.REQUIRE_RATE_LIMIT==='true')return fail('security_not_configured',503);
 if(writes.has(method)&&request.body){
  // Read no more than MAX bytes even for chunked requests; reconstruct a bounded request.
  const reader=request.body.getReader(),parts=[];let bytes=0;
  try{while(true){const {done,value}=await reader.read();if(done)break;bytes+=value.byteLength;if(bytes>MAX){await reader.cancel();return fail('too_large',413)}parts.push(value)}}finally{reader.releaseLock()}
  const data=new Uint8Array(bytes);let offset=0;for(const p of parts){data.set(p,offset);offset+=p.byteLength}
  return new Request(request.url,{method,headers:request.headers,body:data});
 }
 return null;
}
export function secureHeaders(response,api=false){
 const h=new Headers(response.headers);h.set('X-Content-Type-Options','nosniff');h.set('Referrer-Policy','strict-origin-when-cross-origin');h.set('X-Frame-Options','DENY');h.set('Permissions-Policy','camera=(), microphone=(), payment=()');if(api)h.set('Cache-Control','no-store');
 return new Response(response.body,{status:response.status,statusText:response.statusText,headers:h});
}
