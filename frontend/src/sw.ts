/// <reference lib="webworker" />
import { precacheAndRoute } from 'workbox-precaching';

declare const self: ServiceWorkerGlobalScope & { __WB_MANIFEST: Array<unknown> };
precacheAndRoute(self.__WB_MANIFEST);

self.addEventListener('push', (event: PushEvent) => {
  let payload: { title?: string; body?: string; intakeId?: string } = {};
  try { payload = event.data?.json() ?? {}; } catch { payload = { body: event.data?.text() }; }
  const url = payload.intakeId
    ? `/?intakeId=${encodeURIComponent(payload.intakeId)}`
    : '/';
  event.waitUntil((async () => {
    await self.registration.showNotification(payload.title ?? 'Напоминание о приёме', {
      body: payload.body ?? 'Пора проверить расписание лекарств',
      icon: '/favicon.svg', badge: '/favicon.svg',
      tag: payload.intakeId ? `intake-${payload.intakeId}` : undefined,
      data: { url, intakeId: payload.intakeId },
    });
  })());
});

self.addEventListener('notificationclick', (event: NotificationEvent) => {
  event.notification.close();
  const target = new URL('/', self.location.origin);
  const intakeId = event.notification.data?.intakeId;
  if (typeof intakeId === 'string') target.searchParams.set('intakeId', intakeId);
  event.waitUntil((async () => {
    const clients = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const client of clients) {
      if ('focus' in client) {
        await client.navigate(target.href);
        return client.focus();
      }
    }
    return self.clients.openWindow(target.href);
  })());
});
