'use strict';

// The landing page is an app: it is installed, it keeps its shell offline, and a script is
// never answered with the page. The cache name carries the page build, so a device holding
// the previous shell drops it instead of keeping a stale one beside the new one.
// Archive: popit-shell ruling 2026-11-26, service-worker-never-serves-pages-as-scripts.
const SHELL = 'deadlock-classic-landing-26c60da7';
const FILES = ['./', './app.js', './icon.svg', './manifest.webmanifest',
               './controls.css', './contour.js', './contour.json'];

self.addEventListener('install', function (event) {
  event.waitUntil(caches.open(SHELL).then(function (cache) { return cache.addAll(FILES); }));
  self.skipWaiting();
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (key) { return key !== SHELL; })
        .map(function (key) { return caches.delete(key); }));
    })
  );
  self.clients.claim();
});

self.addEventListener('fetch', function (event) {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  if (url.origin !== location.origin) return;
  event.respondWith(
    fetch(event.request).then(function (response) {
      if (!response.ok) return response;
      const copy = response.clone();
      caches.open(SHELL).then(function (cache) { cache.put(event.request, copy); });
      return response;
    }).catch(function () { return caches.match(event.request); })
  );
});
