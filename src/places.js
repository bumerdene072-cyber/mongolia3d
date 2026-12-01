// Curated preview coordinates, approximate; not navigation entrances.
const languages=['en','ru','zh','ko','ja','kk','de','tr','mn'];
const records=[
['ulaanbaatar','city',106.9057,47.9184,['Ulaanbaatar','Улан-Батор','乌兰巴托','울란바토르','ウランバートル','Ұланбатыр','Ulaanbaatar','Ulan Batur','Улаанбаатар'],'🏙','Ulaanbaatar'],
['khuvsgul','nature',100.20,51.10,['Lake Khövsgöl','Хубсугул','库苏古尔湖','홉스골 호수','フブスグル湖','Хөвсгөл көлі','Chöwsgöl-See','Hövsgöl Gölü','Хөвсгөл нуур'],'◈','Lake Khövsgöl'],
['khatgal','city',100.16,50.44,['Khatgal','Хатгал','哈特嘎勒','하트갈','ハトガル','Хатгал','Chatgal','Hatgal','Хатгал'],'⌂','Khatgal'],
['erdene-zuu','heritage',102.844,47.202,['Erdene Zuu Monastery','Эрдэни-Дзу','额尔德尼召','에르덴 조 사원','エルデネ・ゾー','Эрдэнэ-Зуу монастыры','Kloster Erdene Dsuu','Erdene Zuu Manastırı','Эрдэнэ Зуу хийд'],'◇','Orkhon Valley Cultural Landscape'],
['kharkhorin','city',102.84,47.20,['Kharkhorin','Хархорин','哈拉和林','하르호린','ハラホリン','Хархорин','Charchorin','Harhorin','Хархорин'],'⌂','Kharkhorin'],
['terelj','nature',107.48,47.99,['Gorkhi-Terelj','Горхи-Тэрэлж','特勒吉国家公园','테렐지 국립공원','テレルジ国立公園','Горхи-Тэрэлж','Gorchi-Tereldsch','Terelj Milli Parkı','Горхи-Тэрэлж'],'△','Gorkhi-Terelj National Park'],
['chinggis','heritage',107.529,47.808,['Chinggis Khan Statue','Статуя Чингисхана','成吉思汗骑马像','칭기즈 칸 기마상','チンギス・ハーン騎馬像','Шыңғыс хан ескерткіші','Dschingis-Khan-Reiterstatue','Cengiz Han Heykeli','Чингис хааны морьт хөшөө'],'◇','Genghis Khan Equestrian Statue'],
['bayanzag','nature',103.72,44.14,['Flaming Cliffs','Баянзаг','火焰崖','불타는 절벽','炎の崖','Баянзаг','Flammende Klippen','Alevli Kayalıklar','Баянзаг'],'△','Flaming Cliffs'],
['khongor','nature',102.17,43.77,['Khongor Sand Dunes','Хонгорын элс','洪戈尔沙丘','홍고르 모래언덕','ホンゴル砂丘','Хонгор құмдары','Khongor-Sanddünen','Hongor Kumulları','Хонгорын элс'],'△','Khongoryn Els'],
['yol','nature',104.05,43.49,['Yolyn Am','Ёлын-Ам','鹰谷','욜린암','ヨリーン・アム','Ёлын ам','Yolyn-Am-Schlucht','Yolın Am Vadisi','Ёлын ам'],'△','Yolyn Am'],
['orkhon','nature',101.95,46.79,['Orkhon Waterfall','Орхонский водопад','鄂尔浑瀑布','오르혼 폭포','オルホン滝','Орхон сарқырамасы','Orchon-Wasserfall','Orhun Şelalesi','Улаан цутгалан'],'◈','Orkhon Valley Cultural Landscape'],
['amarbayasgalant','heritage',105.09,49.48,['Amarbayasgalant Monastery','Амарбаясгалант','阿玛尔巴雅斯嘎朗图寺','아마르바야스갈란트 사원','アマルバヤスガラント寺院','Амарбаясгалант монастыры','Kloster Amarbayasgalant','Amarbayasgalant Manastırı','Амарбаясгалант хийд'],'◇','Amarbayasgalant Monastery'],
['tavan-bogd','nature',87.82,49.15,['Altai Tavan Bogd','Алтай-Таван-Богд','阿尔泰五圣山','알타이 타반복드','アルタイ・タワン・ボグド','Алтай Таван Богд','Altai Tawan Bogd','Altay Tavan Bogd','Алтай Таван богд'],'△','Altai Tavan Bogd National Park'],
['ugii','nature',102.76,47.77,['Ögii Lake','Огий-Нуур','乌吉湖','우기 호수','ウギー湖','Өгий көлі','Ögii-See','Ögii Gölü','Өгий нуур'],'◈','Ögii Lake']
];
export const places=records.map(([id,category,lon,lat,names,icon,source])=>({id,category,lon,lat,names:Object.fromEntries(languages.map((l,i)=>[l,names[i]])),icon,source:'https://www.wikidata.org/w/index.php?search='+encodeURIComponent(source),osm:'https://www.openstreetmap.org/?mlat='+lat+'&mlon='+lon+'#map=12/'+lat+'/'+lon}));
export const nameOf=(p,l)=>p.names[l]||p.names.en||p.names.und||p.names.mn||Object.values(p.names)[0]||p.id;
