// Service worker do Meu Treino: abre rápido, funciona sem internet e avisa quando tem versão nova
const V='mt-v112';
const SHELL=['./','./index.html','./app.js','./fonts/barlow-condensed-latin-600-normal.woff2','./fonts/barlow-condensed-latin-700-normal.woff2','./fonts/barlow-condensed-latin-800-normal.woff2','./fonts/barlow-latin-400-normal.woff2','./fonts/barlow-latin-500-normal.woff2','./fonts/barlow-latin-600-normal.woff2','./boneco-m.webp','./boneco-f.webp','./manifest.webmanifest','./icon-192.png','./icon-512.png','./alarme-voz.wav'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(SHELL.map(u=>new Request(u,{cache:'reload'})))))});
self.addEventListener('message',e=>{if(e.data==='skip')self.skipWaiting()});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==V).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{
  const u=new URL(e.request.url);
  if(e.request.method!=='GET'||u.origin!==location.origin||u.pathname.endsWith('.apk')||u.pathname.endsWith('/privacidade.html'))return;
  const nav=e.request.mode==='navigate';
  e.respondWith(caches.open(V).then(c=>c.match(nav?'./index.html':e.request,{ignoreSearch:nav}).then(h=>h||fetch(e.request).then(r=>{if(r.ok&&!nav)c.put(e.request,r.clone());return r}).catch(()=>c.match('./index.html')))));
});
// notificações push
self.addEventListener('push',e=>{let d={};try{d=e.data?e.data.json():{}}catch(x){d={title:'Meu Treino',body:e.data?e.data.text():''}}
  // som: silent:false + vibração fazem o Android tocar o som do canal; se o app estiver aberto, ele toca um bip também
  const t=d.title||'Meu Treino';
  e.waitUntil(Promise.all([self.registration.showNotification(t,{body:d.body||'',tag:d.tag||undefined,renotify:!!d.tag,silent:false,vibrate:[200,100,200],icon:'icon-192.png',badge:'badge.png',data:{url:d.url||'./?app=1'}}),
    self.clients.matchAll({type:'window'}).then(cs=>cs.forEach(c=>c.postMessage({ding:1})))]))});
self.addEventListener('notificationclick',e=>{e.notification.close();const url=(e.notification.data&&e.notification.data.url)||'./?app=1';
  e.waitUntil(self.clients.matchAll({type:'window',includeUncontrolled:true}).then(cs=>{for(const c of cs){if(c.url.includes('/meu-treino/')&&'focus' in c){c.postMessage({open:url});return c.focus()}}return self.clients.openWindow(url)}))});
