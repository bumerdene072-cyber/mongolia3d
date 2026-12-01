import test from 'node:test';import assert from 'node:assert/strict';import {estimateCost,drivingDays} from '../src/estimates.js';import {messages,locales} from '../src/i18n.js';import '../src/platform-i18n.js';import worker from '../services/api/worker.js';
test('platform UI messages in all nine locales',()=>{for(const l of Object.keys(locales)){assert.deepEqual(Object.keys(messages[l]),Object.keys(messages.en));assert.ok(Object.values(messages[l]).every(Boolean))}});
test('budget uses user inputs and group lodging',()=>{const x=estimateCost({km:500,days:3,people:2,litersPer100:10,fuelPerLiter:3000,lodgingPerNight:100000,foodPerPersonDay:50000,other:0});assert.equal(x.liters,50);assert.equal(x.total,650000)});
test('driving days flag oversized legs',()=>{const d=drivingDays([{from:0,to:1,km:100,seconds:7200},{from:1,to:2,km:150,seconds:10800},{from:2,to:3,km:400,seconds:25200}],6);assert.equal(d.length,2);assert.equal(d[1].overLimit,true)});
test('unconfigured platform APIs return 503',async()=>{for(const p of ['catalog','listings','weather','admin/places'])assert.equal((await worker.fetch(new Request('https://example.com/api/'+p),{})).status,503)});
test('tiles require an explicit bucket and do not fall back to app shell',async()=>{assert.equal((await worker.fetch(new Request('https://example.com/tiles/terrain/5/1/1.png'),{})).status,404)});
test('anonymous admin requests fail closed',async()=>{const r=await worker.fetch(new Request('https://example.com/api/admin/places'),{SUPABASE_URL:'https://example.com',SUPABASE_ANON_KEY:'placeholder'});assert.equal(r.status,401)});

