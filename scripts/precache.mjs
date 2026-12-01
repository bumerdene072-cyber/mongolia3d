import {readdir,writeFile} from 'node:fs/promises';
const assets=(await readdir('dist/assets')).filter(x=>/\.(js|css)$/.test(x)).map(x=>'/assets/'+x);
const data=(await readdir('dist/data').catch(()=>[])).filter(x=>/\.(json|geojson)$/.test(x)).map(x=>'/data/'+x);
await writeFile('dist/precache.json',JSON.stringify(['/',...assets,...data,'/icon.svg','/manifest.webmanifest']));
