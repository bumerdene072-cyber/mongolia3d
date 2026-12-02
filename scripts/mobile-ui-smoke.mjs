import {chromium} from 'playwright';import {mkdir,writeFile} from 'node:fs/promises';
const browser=await chromium.launch({headless:true,args:['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const base='http://127.0.0.1:4173',results=[];
try{await mkdir('mobile-qa',{recursive:true});for(const viewport of [{width:320,height:720},{width:390,height:844},{width:430,height:932},{width:1440,height:900}]){
 const page=await browser.newPage({viewport,deviceScaleFactor:1});const errors=[];page.on('pageerror',e=>errors.push(e.message));await page.goto(base,{waitUntil:'domcontentloaded'});await page.locator('.map-actions').first().waitFor({timeout:60000});await page.locator('.place').first().waitFor();
 await page.waitForTimeout(1000);
 const inspect=()=>page.evaluate(()=>({overflow:document.documentElement.scrollWidth>innerWidth+2,nav:document.querySelector('header nav').getBoundingClientRect().toJSON(),mapVisible:getComputedStyle(document.querySelector('.map-stack')).display!=='none',navButtons:[...document.querySelectorAll('header nav button')].map(x=>x.getBoundingClientRect().height)}));
 const initial=await inspect();if(initial.overflow)throw Error('Horizontal overflow '+viewport.width);
 if(viewport.width<=850){if(initial.nav.bottom>viewport.height+2||initial.nav.bottom<viewport.height-2)throw Error('Bottom navigation not viewport fixed');await page.locator('.mobile-view-switch button').nth(1).click();if((await inspect()).mapVisible)throw Error('List toggle did not hide map');await page.locator('.mobile-view-switch button').nth(0).click();if(!(await inspect()).mapVisible)throw Error('Map toggle failed');}
 await page.screenshot({path:'mobile-qa/explore-'+viewport.width+'.png'});
 await page.locator('.place-main').first().click();await page.locator('.detail h3').first().waitFor();await page.locator('.detail .primary').first().click();await page.locator('header nav button').nth(1).click();await page.locator('.stop').first().waitFor();if(viewport.width<=850&&(await inspect()).mapVisible)throw Error('Trip view should focus on planner');
 await page.screenshot({path:'mobile-qa/trip-'+viewport.width+'.png'});
 await page.locator('select[aria-label="Language"]').selectOption('mn');await page.waitForFunction(()=>document.documentElement.lang==='mn');await page.locator('header nav button').nth(0).click();await page.locator('.place').first().waitFor();const end=await inspect();if(end.overflow||errors.length)throw Error('Mobile layout or JS error '+JSON.stringify({viewport,errors,end}));results.push({viewport,initial,passed:true,errors});await page.close();
 }await writeFile('mobile-qa/report.json',JSON.stringify({realBrowser:true,results},null,2));}finally{await browser.close()}
