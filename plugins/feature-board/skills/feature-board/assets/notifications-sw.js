// Notifications only. Never intercept requests or cache authenticated pages.
self.addEventListener("push", event => {
  const { project, id, title, reason } = event.data.json();
  event.waitUntil(self.registration.showNotification(reason, {
    body: project ? project + " · " + title : title,
    tag: JSON.stringify([project, id]), icon: "/workflow-192.png",
    data: { project, id }
  }));
});

self.addEventListener("notificationclick", event => {
  event.notification.close();
  const { project, id } = event.notification.data;
  const path = project ? "/boards/" + encodeURIComponent(project) + "/" : "/";
  const url = new URL(path, self.location.origin);
  if (id) url.searchParams.set("task", id);
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    const target = windows.find(client => new URL(client.url).pathname === path);
    if (!target) return self.clients.openWindow(url.href);
    await target.focus();
    if (id) target.postMessage({ task: id });
  })());
});
