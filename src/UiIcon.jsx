import React from 'react';
const paths={
 explore:<><circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5 5-2Z"/></>,
 plan:<><circle cx="6" cy="5" r="2"/><circle cx="18" cy="19" r="2"/><path d="M8 5h7a4 4 0 0 1 0 8H9a3 3 0 0 0 0 6h7"/></>,
 saved:<path d="M6 4h12v17l-6-4-6 4V4Z"/>,
 tools:<><rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/></>,
 search:<><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 4 4"/></>,
 map:<><path d="m3 5 6-2 6 2 6-2v16l-6 2-6-2-6 2V5Z"/><path d="M9 3v16M15 5v16"/></>,
 list:<><path d="M8 5h13M8 12h13M8 19h13"/><path d="M3 5h.01M3 12h.01M3 19h.01" strokeWidth="3"/></>,
 nature:<><path d="m2 19 7-11 5 7 3-5 5 9H2Z"/><path d="m7 11 2 2 2-2"/></>,
 heritage:<><path d="m3 8 9-5 9 5H3ZM4 20h16M6 11v6m6-6v6m6-6v6"/></>,
 city:<><path d="M3 20V9h6v11M9 20V4h7v16m0 0V11h5v9M2 20h20"/><path d="M12 7h1m-1 4h1m-1 4h1"/></>,
 region:<><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c5 5 5 13 0 18-5-5-5-13 0-18Z"/></>,
 stay:<><path d="M3 18V7m18 11v-7H3m2 0V8h6v3m-8 5h18"/></>,
 service:<><path d="M12 4v16M4 12h16"/></>,
 check:<path d="m5 12 4 4 10-10"/>,
 plus:<path d="M12 5v14M5 12h14"/>,
 close:<path d="m6 6 12 12M18 6 6 18"/>,
 globe:<><circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/></>
};
export default function UiIcon({name,size=22,...props}){return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" {...props}>{paths[name]||paths.map}</svg>}
export function BrandMark(){return <svg width="43" height="43" viewBox="0 0 44 44" fill="none" aria-hidden="true"><rect x="1" y="1" width="42" height="42" rx="13" stroke="currentColor" strokeOpacity=".6"/><path d="M8 31 22 9 36 31H8Z" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round"/><path d="m14 22 8 4 8-4M22 26v5" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round"/><circle cx="22" cy="9" r="2" fill="currentColor"/></svg>}
