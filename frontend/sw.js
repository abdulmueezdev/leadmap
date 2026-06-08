const CACHE_NAME = 'leadmap-static-v1';
const DATA_CACHE_NAME = 'leadmap-data-v1';
const HTML_CACHE_NAME = 'leadmap-html-v1';

const STATIC_ASSETS = [
    '/css/base.css',
    '/css/layout.css',
    '/js/supabase.js',
    '/js/auth.js',
    '/js/layout.js',
    '/js/api.js',
    '/offline.html',
    'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap',
    'https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap',
    'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm'
];

self.addEventListener('install', event => {
    event.waitUntil(
        caches.open(CACHE_NAME).then(cache => {
            console.log('Opened cache');
            return cache.addAll(STATIC_ASSETS);
        })
    );
    self.skipWaiting();
});

self.addEventListener('activate', event => {
    const cacheWhitelist = [CACHE_NAME, DATA_CACHE_NAME, HTML_CACHE_NAME];
    event.waitUntil(
        caches.keys().then(cacheNames => {
            return Promise.all(
                cacheNames.map(cacheName => {
                    if (cacheWhitelist.indexOf(cacheName) === -1) {
                        return caches.delete(cacheName);
                    }
                })
            );
        })
    );
    self.clients.claim();
});

self.addEventListener('fetch', event => {
    const url = new URL(event.request.url);

    // Strategy 1: Stale-While-Revalidate for API Data
    if (url.pathname.startsWith('/v1/') || url.pathname.startsWith('/api/')) {
        event.respondWith(
            caches.open(DATA_CACHE_NAME).then(cache => {
                return cache.match(event.request).then(response => {
                    const fetchPromise = fetch(event.request).then(networkResponse => {
                        if (event.request.method === 'GET' && networkResponse.ok) {
                            cache.put(event.request, networkResponse.clone());
                        }
                        return networkResponse;
                    }).catch(() => response);
                    
                    return response || fetchPromise;
                });
            })
        );
        return;
    }

    // Strategy 2: Network-First for HTML pages
    if (event.request.mode === 'navigate' || (event.request.method === 'GET' && event.request.headers.get('accept').includes('text/html'))) {
        event.respondWith(
            fetch(event.request)
                .then(response => {
                    return caches.open(HTML_CACHE_NAME).then(cache => {
                        cache.put(event.request.url, response.clone());
                        return response;
                    });
                })
                .catch(() => {
                    return caches.match(event.request.url).then(response => {
                        return response || caches.match('/offline.html');
                    });
                })
        );
        return;
    }

    // Strategy 3: Cache-First for static assets (CSS, JS, Fonts)
    event.respondWith(
        caches.match(event.request).then(response => {
            return response || fetch(event.request).then(networkResponse => {
                // Ignore caching opaque responses (like some CDN resources without CORS) unless absolutely needed
                if (networkResponse && networkResponse.status === 200) {
                    return caches.open(CACHE_NAME).then(cache => {
                        cache.put(event.request, networkResponse.clone());
                        return networkResponse;
                    });
                }
                return networkResponse;
            });
        })
    );
});
