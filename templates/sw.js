const CACHE='bhavnagar-help-hub-v1';
const CORE=['/','/static/style.css','/static/app.js','/static/manifest.json'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(CORE))));
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
self.addEventListener('fetch',event=>{
  const request=event.request; const url=new URL(request.url);
  if(request.method!=='GET'||url.origin!==self.location.origin||url.pathname.startsWith('/login')||url.pathname.startsWith('/register')||url.pathname.startsWith('/dashboard')||url.pathname.startsWith('/admin')) return;
  event.respondWith(fetch(request).then(response=>{if(response.ok&&url.pathname!=='/') {const copy=response.clone();caches.open(CACHE).then(cache=>cache.put(request,copy));}return response;}).catch(()=>caches.match(request).then(cached=>cached||caches.match('/'))));
});
