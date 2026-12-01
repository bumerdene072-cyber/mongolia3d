import {chromium} from 'playwright';import {mkdir,writeFile} from 'node:fs/promises';
const browser=await chromium.launch({headless:true,args:['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const base=process.env.TEST_BASE_URL||'http://127.0.0.1:4173';const report=[];
try{
for(const [name,viewport] of [['desktop',{width:1440,height:900}],['mobile',{width:390,height:844}]]){
 const page=await browser.newPage({viewport,deviceScaleFactor:1});let errors=[],failed=[],bytes=0;
 page.on('pageerror',e=>errors.push(e.message));page.on('requestfailed',r=>failed.push({url:r.url(),error:r.failure()?.errorText}));await page.addInitScript(()=>{window.__lcp=0;try{new PerformanceObserver(l=>{for(const e of l.getEntries())window.__lcp=e.startTime}).observe({type:'largest-contentful-paint',buffered:true})}catch{}});
 const start=Date.now();await page.goto(base,{waitUntil:'domcontentloaded'});await page.locator('.map-actions').first().waitFor({timeout:60000});const mapReadyMs=Date.now()-start;
 if(await page.locator('.map canvas').count()<1)throw Error('missing map canvas');
 await page.waitForTimeout(1200);
 const metrics=await page.evaluate(()=>({lcpMs:window.__lcp,domContentLoadedMs:performance.getEntriesByType('navigation')[0]?.domContentLoadedEventEnd,transferBytes:performance.getEntriesByType('resource').reduce((s,x)=>s+x.transferSize,0),resourceCount:performance.getEntriesByType('resource').length,overflow:document.documentElement.scrollWidth>innerWidth+2}));
 await page.locator('select[aria-label="Language"]').selectOption('mn');if(await page.locator('html').getAttribute('lang')!=='mn')await page.waitForFunction(()=>document.documentElement.lang==='mn');
 await page.locator('.place-main').first().click();await page.locator('.detail h3').first().waitFor();
 await page.locator('.detail .primary').first().click();await page.locator('header nav button').nth(1).click();await page.locator('.stop').first().waitFor();
 await page.locator('header nav button').nth(3).click();await page.locator('.travel-tools').waitFor();
 await page.locator('.travel-tools form input[type=email]').waitFor();
 await mkdir('qa',{recursive:true});await page.screenshot({path:'qa/'+name+'.png'});
 report.push({name,mapReadyMs,...metrics,jsErrors:errors,failedRequests:failed,smokePassed:errors.length===0});
 await page.close();
}
await writeFile('qa/performance.json',JSON.stringify({environment:'CI Chromium software WebGL; not field data or production load test',results:report},null,2));
if(report.some(r=>!r.smokePassed||r.overflow))throw Error('browser smoke failed');
}finally{await browser.close()}
