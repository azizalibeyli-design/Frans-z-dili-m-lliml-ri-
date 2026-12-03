const V='geopulse-v3';
const CORE=['./','index.html','manifest.json','icon-192.png','icon-512.png','lib/d3.min.js','lib/topojson-client.min.js','lib/countries-110m.json','lib/pdf.min.js','lib/pdf.worker.min.js','data/latest.json','data/archive/index.json'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(CORE)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('geopulse-')&&x!==V).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{
  if(e.request.method!=='GET')return;
  const u=new URL(e.request.url);
  if(u.origin!==location.origin)return;
  const key=u.pathname.endsWith('/')?u.pathname+'index.html':u.pathname;
  // Hər şey: əvvəl internet, alınmasa yaddaşdakı nüsxə (oflayn rejim)
  e.respondWith(fetch(e.request,{cache:'no-cache'}).then(r=>{if(r.ok){const c=r.clone();caches.open(V).then(x=>x.put(key,c))}return r})
    .catch(()=>caches.match(key).then(r=>r||caches.match(e.request,{ignoreSearch:true})).then(r=>r||caches.match('index.html'))));
});
