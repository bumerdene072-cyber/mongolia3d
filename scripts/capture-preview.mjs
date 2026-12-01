import {chromium} from 'playwright';
import {mkdir,writeFile} from 'node:fs/promises';
const base='http://127.0.0.1:4173';
const browser=await chromium.launch({headless:true,args:['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
await mkdir('preview-output',{recursive:true});
const errors=[];
async function capture(name,viewport,mobile=false){
  const page=await browser.newPage({viewport,deviceScaleFactor:1,isMobile:mobile,hasTouch:mobile});
  page.on('pageerror',e=>errors.push({name,error:e.message}));
  await page.goto(base,{waitUntil:'domcontentloaded',timeout:60000});
  await page.locator('.place').first().waitFor({timeout:60000});
  await page.locator('.map-actions').first().waitFor({timeout:60000});
  await page.waitForTimeout(5000);
  const canvas=await page.locator('.map canvas').count();
  if(!canvas)throw Error('Actual WebGL map canvas missing');
  await page.screenshot({path:'preview-output/'+name+'.png',fullPage:false});
  if(!mobile){
    await page.locator('.place-main').filter({hasText:'Erdene Zuu'}).first().click();
    await page.waitForTimeout(4000);
    await page.screenshot({path:'preview-output/destination.png'});
  }
  await page.close();
}
try{
 await capture('desktop',{width:1440,height:1000});
 await capture('mobile',{width:390,height:844},true);
 await writeFile('preview-output/preview-report.json',JSON.stringify({sourceCommit:process.env.GITHUB_SHA,actualBrowser:true,localAtlas:true,screenshots:['desktop.png','mobile.png','destination.png'],pageErrors:errors,scope:'Static preview, no production API/database or payment. National preview imagery is NASA Blue Marble 2004, regional images Sentinel-2 2026. High-detail source archives are separate.'},null,2));
}finally{await browser.close()}
