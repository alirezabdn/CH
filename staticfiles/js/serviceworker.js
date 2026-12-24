const CACHE='rascheck-shell-v24';
const ASSETS=['/static/offline.html','/static/css/style.css','/static/css/style.css?v=reminder-columns24','/static/js/app.js','/static/images/icon-192.png','/static/images/icon-512.png','/static/images/dashboard.png','/static/images/calculation.png','/static/images/reminders.png'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(ASSETS)).then(()=>self.skipWaiting())));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key.startsWith('rascheck-shell-')&&key!==CACHE).map(key=>caches.delete(key)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{
 if(event.request.method!=='GET'||new URL(event.request.url).origin!==location.origin)return;
 if(event.request.mode==='navigate'){
   event.respondWith(fetch(event.request).catch(()=>caches.match('/static/offline.html')));return;
 }
 if(new URL(event.request.url).pathname.startsWith('/static/')){
   event.respondWith(fetch(event.request).catch(()=>caches.match(event.request)));return;
 }
});
