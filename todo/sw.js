/* To-do-App Finn + Pascal — Service Worker (29.11.2026).
   Eigener Worker mit Scope /todo/, getrennt vom Prophos-Worker (/sw.js, Scope /): eigene Push-Abos, eigener
   VAPID-Schlüssel. Wie dort bewusst dumm gehalten: anzeigen und öffnen. Kein Offline-Cache — sonst liefe nach
   einem Deploy tagelang die alte App. */
self.addEventListener('install',  () => self.skipWaiting())
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()))

self.addEventListener('push', event => {
  // Auch ohne lesbare Nutzdaten etwas zeigen: eine stumme Push wertet der Browser als Missbrauch
  let d = {}
  try { d = event.data ? event.data.json() : {} } catch (_) { d = {} }
  const icon = new URL('icon-192.png', self.registration.scope).href
  event.waitUntil(Promise.all([
    self.registration.showNotification(d.titel || 'To-dos', {
      body: d.text || '', icon, badge: icon,
      // ein Eintrag je To-do; renotify, damit eine Erinnerung zum selben To-do wieder klingelt
      // url bringt den Raum-Schlüssel mit (#k=…) — nur annehmen, wenn sie in diesen Ordner zeigt
      tag: d.tag || 'todo', renotify: true,
      data: { url: (d.url || '').startsWith(self.registration.scope) ? d.url : self.registration.scope },
    }),
    // offene App sofort nachladen lassen
    self.clients.matchAll({ type: 'window', includeUncontrolled: true })
      .then(cs => cs.forEach(c => c.postMessage('todo-neu'))),
  ]))
})

self.addEventListener('notificationclick', event => {
  event.notification.close()
  // Zwei Räume (Finn + Pascal, Finn + Emin) können nebeneinander offen sein → das Fenster mit GENAU diesem Raum
  // nach vorn holen, sonst den Raum neu öffnen
  const ziel = (event.notification.data && event.notification.data.url) || self.registration.scope
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(cs => {
      const offen = cs.find(c => c.url === ziel)
      return offen ? offen.focus() : self.clients.openWindow(ziel)
    })
  )
})
