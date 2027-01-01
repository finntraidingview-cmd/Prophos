// Service Worker NUR für die Spaß-Seite /sleep („Ready for Sleep“).
// Wichtig: wird mit scope '/sleep' registriert und hat bewusst KEINEN fetch-Handler –
// er darf prophos.html und den Rest der Origin nie anfassen oder cachen (Finn 01.01.2027).
// Aufgabe: Push-Nachrichten als Benachrichtigung zeigen und beim Antippen die App öffnen.
self.addEventListener('install', function(){ self.skipWaiting(); });
self.addEventListener('activate', function(e){ e.waitUntil(self.clients.claim()); });

self.addEventListener('push', function(e){
  var d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = { body: e.data ? e.data.text() : '' }; }
  var zeige = function(){
    return self.registration.showNotification(d.title || 'Ready for Sleep', {
      body: d.body || '', icon: '/sleep-icon-192.png', badge: '/sleep-icon-192.png', tag: d.tag || 'sleep'
    });
  };
  // iOS verlangt zu jedem Push eine sichtbare Benachrichtigung (sonst kündigt es das Abo) –
  // dort also immer zeigen. Überall sonst: ist die App gerade sichtbar, reicht ihre Blase.
  if (/iphone|ipad|ipod/i.test(self.navigator.userAgent)) { e.waitUntil(zeige()); return; }
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function(cs){
    for (var i = 0; i < cs.length; i++) {
      if (cs[i].visibilityState === 'visible' && new URL(cs[i].url).pathname.indexOf('/sleep') === 0) return;
    }
    return zeige();
  }));
});

self.addEventListener('notificationclick', function(e){
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function(cs){
    for (var i = 0; i < cs.length; i++) {
      if (new URL(cs[i].url).pathname.indexOf('/sleep') === 0 && 'focus' in cs[i]) return cs[i].focus();
    }
    return self.clients.openWindow('/sleep');
  }));
});
