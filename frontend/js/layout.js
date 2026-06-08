export function initLayout(pageTitle = 'Dashboard') {
    // Inject PWA Manifest
    const manifestLink = document.createElement('link');
    manifestLink.rel = 'manifest';
    manifestLink.href = '/manifest.json';
    document.head.appendChild(manifestLink);

    // Register Service Worker
    if ('serviceWorker' in navigator) {
        window.addEventListener('load', () => {
            navigator.serviceWorker.register('/sw.js').catch(err => {
                console.log('ServiceWorker registration failed: ', err);
            });
        });
    }

    const layoutHTML = `
        <!-- Sidebar -->
        <aside class="sidebar" id="sidebar">
            <div class="sidebar-header" style="padding: 24px; display: flex; align-items: center; gap: 12px; margin-bottom: 32px;">
                <div style="width: 32px; height: 32px; background-color: var(--accent); border-radius: var(--radius-sm); display: flex; align-items: center; justify-content: center;">
                    <span class="material-symbols-outlined" style="color: white; font-size: 20px;">leaderboard</span>
                </div>
                <div>
                    <h1 style="font-size: 20px; font-weight: 700; margin: 0; color: var(--accent); line-height: 1;">LeadMap</h1>
                    <p style="font-size: 10px; text-transform: uppercase; letter-spacing: 1px; color: var(--text-muted); margin: 4px 0 0 0; font-weight: 700;">Sales Intelligence</p>
                </div>
            </div>
            <nav class="sidebar-nav" style="flex-grow: 1; display: flex; flex-direction: column; gap: 4px; padding: 0 12px;">
                <a href="/index.html" class="nav-item ${window.location.pathname.endsWith('index.html') || window.location.pathname === '/' ? 'active' : ''}">
                    <span class="material-symbols-outlined">dashboard</span>
                    <span>Dashboard</span>
                </a>
                <a href="/leads.html" class="nav-item ${window.location.pathname.includes('lead') ? 'active' : ''}">
                    <span class="material-symbols-outlined">leaderboard</span>
                    <span>Leads</span>
                </a>
                <a href="/discover.html" class="nav-item ${window.location.pathname.includes('discover') ? 'active' : ''}">
                    <span class="material-symbols-outlined">search</span>
                    <span>Discover</span>
                </a>
                <a href="/campaigns.html" class="nav-item ${window.location.pathname.includes('campaign') ? 'active' : ''}">
                    <span class="material-symbols-outlined">campaign</span>
                    <span>Campaigns</span>
                </a>
                <a href="/rules.html" class="nav-item ${window.location.pathname.includes('rules') ? 'active' : ''}">
                    <span class="material-symbols-outlined">rule</span>
                    <span>Scoring Rules</span>
                </a>
                <a href="/settings.html" class="nav-item ${window.location.pathname.includes('settings') ? 'active' : ''}">
                    <span class="material-symbols-outlined">settings</span>
                    <span>Settings</span>
                </a>
                <a href="/suppression.html" class="nav-item ${window.location.pathname.includes('suppression') ? 'active' : ''}">
                    <span class="material-symbols-outlined">block</span>
                    <span>Suppression List</span>
                </a>
                <a href="/exports.html" class="nav-item ${window.location.pathname.includes('exports') ? 'active' : ''}">
                    <span class="material-symbols-outlined">download</span>
                    <span>Exports</span>
                </a>
            </nav>
            <div style="padding: 0 12px; margin-top: auto; padding-top: 24px; border-top: 1px solid var(--border);">
                <button id="logoutBtn" class="nav-item" style="width: 100%; border: none; background: transparent; cursor: pointer; text-align: left;">
                    <span class="material-symbols-outlined">logout</span>
                    <span>Logout</span>
                </button>
            </div>
        </aside>

        <!-- Topbar -->
        <header class="topbar">
            <div style="display: flex; align-items: center; gap: 8px; color: var(--text-muted); font-size: 14px;">
                <span>Resources</span>
                <span class="material-symbols-outlined" style="font-size: 16px;">chevron_right</span>
                <span style="color: var(--text-secondary); font-weight: 500;">${pageTitle}</span>
            </div>
            
            <div style="display: flex; align-items: center; gap: 24px; margin-left: auto;">
                <div style="display: flex; align-items: center; gap: 8px;">
                    <button class="icon-btn">
                        <span class="material-symbols-outlined">notifications</span>
                    </button>
                    <button class="icon-btn">
                        <span class="material-symbols-outlined">help</span>
                    </button>
                </div>
                <div style="height: 32px; width: 1px; background-color: var(--border);"></div>
                <div style="display: flex; align-items: center; gap: 12px;">
                    <div style="text-align: right;">
                        <p id="userNameDisplay" style="margin: 0; font-size: 14px; font-weight: 600; color: var(--text-primary);">Loading...</p>
                        <p style="margin: 4px 0 0 0; font-size: 11px; color: var(--text-muted);">Admin Account</p>
                    </div>
                    <div style="width: 32px; height: 32px; border-radius: 50%; background-color: var(--bg-elevated); border: 1px solid var(--border); display: flex; align-items: center; justify-content: center;">
                        <span class="material-symbols-outlined" style="font-size: 18px;">person</span>
                    </div>
                </div>
            </div>
        </header>
    `;

    // Inject styles for layout elements that are not in base.css or layout.css
    const style = document.createElement('style');
    style.textContent = `
        .nav-item {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 10px 12px;
            border-radius: var(--radius-sm);
            color: var(--text-muted);
            text-decoration: none;
            transition: all 0.2s ease;
            font-size: 14px;
        }
        .nav-item:hover {
            color: var(--text-secondary);
            background-color: rgba(255, 255, 255, 0.05);
        }
        .nav-item.active {
            color: var(--accent);
            background-color: rgba(99, 102, 241, 0.1);
            border-left: 2px solid var(--accent);
        }
        .nav-item .material-symbols-outlined {
            font-size: 20px;
        }
        .icon-btn {
            width: 32px;
            height: 32px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: var(--text-secondary);
            background: transparent;
            border: none;
            border-radius: var(--radius-sm);
            cursor: pointer;
            transition: background-color 0.2s;
        }
        .icon-btn:hover {
            background-color: var(--bg-elevated);
        }
    `;
    document.head.appendChild(style);

    // Create container for layout
    const layoutContainer = document.createElement('div');
    layoutContainer.innerHTML = layoutHTML;
    
    // Insert at beginning of body
    document.body.insertBefore(layoutContainer, document.body.firstChild);

    import('./auth.js').then(({ logout, checkAuth }) => {
        document.getElementById('logoutBtn').addEventListener('click', logout);
        
        checkAuth().then(session => {
            if (session && session.user) {
                document.getElementById('userNameDisplay').textContent = session.user.email.split('@')[0];
                
                // Fetch settings to check mock mode
                import('./api.js').then(({ apiFetch }) => {
                    apiFetch('/settings').then(res => {
                        if (res.data && res.data.mock_data_mode) {
                            const banner = document.createElement('div');
                            banner.style.backgroundColor = 'var(--accent)';
                            banner.style.color = 'white';
                            banner.style.padding = '8px';
                            banner.style.textAlign = 'center';
                            banner.style.fontSize = '13px';
                            banner.style.fontWeight = '600';
                            banner.style.position = 'fixed';
                            banner.style.top = '0';
                            banner.style.left = '0';
                            banner.style.right = '0';
                            banner.style.zIndex = '9999';
                            banner.textContent = 'Mock Mode ON — data is simulated';
                            document.body.appendChild(banner);
                            document.querySelector('.sidebar').style.top = '34px';
                            document.querySelector('.topbar').style.top = '34px';
                            document.querySelector('.main-content').style.paddingTop = '106px';
                        }
                    }).catch(console.error);
                });
            }
        });
    });
}
