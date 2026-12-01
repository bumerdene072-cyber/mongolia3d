import worker from '../services/api/worker.js';
import {performance} from 'node:perf_hooks';
import {mkdir,writeFile} from 'node:fs/promises';
const count=1000,concurrency=20;let next=0;const timings=[],status={};
const env={API_LIMIT:{limit:async()=>({success:true})}};
await Promise.all(Array.from({length:concurrency},async()=>{while(true){const i=next++;if(i>=count)return;const t=performance.now();const r=await worker.fetch(new Request('https://test.invalid/api/health'),env);await r.arrayBuffer();timings.push(performance.now()-t);status[r.status]=(status[r.status]||0)+1}}));
timings.sort((a,b)=>a-b);const q=p=>timings[Math.min(timings.length-1,Math.floor(timings.length*p))];const report={scope:'In-process Worker health handler only; not network, database, routing, payment or production capacity.',requests:count,concurrency,status,p50Ms:q(.5),p95Ms:q(.95),p99Ms:q(.99)};await mkdir('qa',{recursive:true});await writeFile('qa/api-load.json',JSON.stringify(report,null,2));console.log(JSON.stringify(report));if(status[200]!==count)throw Error('API load test failed');
