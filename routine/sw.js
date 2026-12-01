/* Daily Routine — Service Worker (02.12.2026). Eigener Worker mit Scope /routine/, getrennt vom Prophos-Worker (/sw.js) und
   von /todo/: eigene Push-Abos, eigener VAPID-Schlüssel. Bewusst dumm gehalten: anzeigen und öffnen. Kein Offline-Cache —
   sonst liefe nach einem Deploy tagelang die alte App. */
self.addEventListener('install',  () => self.skipWaiting())
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()))

self.addEventListener('push', event => {
  // Auch ohne lesbare Nutzdaten etwas zeigen: eine stumme Push wertet der Browser als Missbrauch
  let d = {}
  try { d = event.data ? event.data.json() : {} } catch (_) { d = {} }
  const icon = new URL('icon-192.png', self.registration.scope).href
  event.waitUntil(Promise.all([
    self.registration.showNotification(d.titel || 'Daily Routine', {
      body: d.text || '', icon, badge: icon, tag: d.tag || 'routine', renotify: true,
      // url bringt den eigenen Schlüssel mit (#k=…) — nur annehmen, wenn sie in diesen Ordner zeigt
      data: { url: (d.url || '').startsWith(self.registration.scope) ? d.url : self.registration.scope },
    }),
    // offene App sofort nachladen lassen
    self.clients.matchAll({ type: 'window', includeUncontrolled: true })
      .then(cs => cs.forEach(c => c.postMessage('routine-neu'))),
  ]))
})

self.addEventListener('notificationclick', event => {
  event.notification.close()
  const ziel = (event.notification.data && event.notification.data.url) || self.registration.scope
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(cs => {
      const offen = cs.find(c => c.url.startsWith(self.registration.scope))
      return offen ? offen.focus() : self.clients.openWindow(ziel)
    })
  )
})
