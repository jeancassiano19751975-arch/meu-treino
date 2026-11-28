// Service worker do Meu Treino: abre rápido, funciona sem internet e avisa quando tem versão nova
const V='mt-v35';
const SHELL=['./','./index.html','./app.js','./manifest.webmanifest','./icon-192.png','./icon-512.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(SHELL.map(u=>new Request(u,{cache:'reload'})))))});
self.addEventListener('message',e=>{if(e.data==='skip')self.skipWaiting()});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==V).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{
  const u=new URL(e.request.url);
  if(e.request.method!=='GET'||u.origin!==location.origin||u.pathname.endsWith('.apk'))return;
  const nav=e.request.mode==='navigate';
  e.respondWith(caches.open(V).then(c=>c.match(nav?'./index.html':e.request,{ignoreSearch:nav}).then(h=>h||fetch(e.request).then(r=>{if(r.ok&&!nav)c.put(e.request,r.clone());return r}).catch(()=>c.match('./index.html')))));
});
