/* global self */

const parsePayload = (data) => {
  try {
    return data.json();
  } catch (_error) {
    return { title: {{ _('Tournament update')|tojson }}, body: data.text() };
  }
};

const resolveAssetUrl = (rawUrl) => {
  if (!rawUrl) {
    return undefined;
  }

  return new URL(rawUrl, self.location.origin).href;
};

const buildNotificationImages = (payload) => ({
  icon: resolveAssetUrl(payload.icon),
  badge: resolveAssetUrl(payload.badge || payload.icon),
  image: resolveAssetUrl(payload.image),
});

const buildNotificationOptions = (payload) => ({
  body: payload.body || '',
  ...buildNotificationImages(payload),
  tag: payload.tag || undefined,
  renotify: Boolean(payload.renotify),
  data: {
    url: payload.url || '/',
  },
});

self.addEventListener('push', (event) => {
  if (!event.data) {
    return;
  }

  const payload = parsePayload(event.data);
  const title = payload.title || {{ _('Tournament update')|tojson }};
  const options = buildNotificationOptions(payload);

  event.waitUntil(self.registration.showNotification(title, options));
});

const resolveClickUrl = (notification) => {
  const rawUrl = notification.data && notification.data.url
    ? notification.data.url
    : '/';
  return new URL(rawUrl, self.location.origin).href;
};

const focusOrOpenWindow = (clients, targetUrl) => {
  for (const client of clients) {
    if (client.url === targetUrl && 'focus' in client) {
      return client.focus();
    }
  }

  if (self.clients.openWindow) {
    return self.clients.openWindow(targetUrl);
  }

  return undefined;
};

self.addEventListener('notificationclick', (event) => {
  event.notification.close();

  const targetUrl = resolveClickUrl(event.notification);

  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true })
      .then((clients) => focusOrOpenWindow(clients, targetUrl))
  );
});
