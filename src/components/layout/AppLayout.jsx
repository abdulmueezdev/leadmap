import React, { useState } from 'react';
import { Outlet, NavLink } from 'react-router-dom';
import { LayoutDashboard, Compass, Users, BriefcaseBusiness, FileText, Settings, ShieldAlert, Download, Menu, LogOut } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../hooks/useAuth';

const AppLayout = () => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const navigate = useNavigate();
  const { signOut } = useAuth();

  const handleSignOut = async () => {
    await signOut();
    setMobileMenuOpen(false);
    navigate('/login', { replace: true });
  };

  const navItems = [
    { to: '/', icon: LayoutDashboard, label: 'DASHBOARD' },
    { to: '/discover', icon: Compass, label: 'DISCOVER' },
    { to: '/leads', icon: Users, label: 'LEADS' },
    { to: '/prospects', icon: BriefcaseBusiness, label: 'PROSPECTS' },
    { to: '/rules', icon: FileText, label: 'RULES' },
    { to: '/suppression', icon: ShieldAlert, label: 'SUPPRESSION' },
    { to: '/exports', icon: Download, label: 'EXPORTS' },
    { to: '/settings', icon: Settings, label: 'SETTINGS' },
  ];

  const bottomNavItems = [
    { to: '/', icon: LayoutDashboard, label: 'DASHBOARD' },
    { to: '/discover', icon: Compass, label: 'DISCOVER' },
    { to: '/leads', icon: Users, label: 'LEADS' },
    { to: '/prospects', icon: BriefcaseBusiness, label: 'PROSPECTS' },
    { to: '/settings', icon: Settings, label: 'SETTINGS' },
  ];

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: 'var(--white)', position: 'relative' }}>
      <style>
        {`
          .sidebar {
            width: 150px;
            background-color: var(--black);
            border-right: var(--border);
            display: flex;
            flex-direction: column;
            align-items: center;
            padding: 24px 0;
          }
          .main-content {
            flex: 1;
            padding: 32px;
            overflow-y: auto;
            position: relative;
          }
          .bottom-nav {
            display: none;
          }
          @media (max-width: 767px) {
            .sidebar {
              display: none;
            }
            .main-content {
              padding: 16px;
              padding-bottom: 72px; /* 56px + 16px extra */
            }
            .bottom-nav {
              display: flex;
              position: fixed;
              bottom: 0;
              left: 0;
              width: 100%;
              height: 56px;
              background-color: var(--white);
              border-top: var(--border);
              z-index: 1000;
              justify-content: space-around;
              align-items: center;
            }
          }
        `}
      </style>

      {/* Desktop Sidebar */}
      <aside className="sidebar">
        <div style={{
          color: 'var(--white)',
          fontFamily: 'var(--font-heading)',
          fontSize: '24px',
          fontWeight: 'bold',
          marginBottom: '48px',
          letterSpacing: '0.05em'
        }}>
          LEADMAP
        </div>
        <nav style={{ display: 'flex', flexDirection: 'column', gap: '24px', width: '100%' }}>
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              style={({ isActive }) => ({
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                gap: '8px',
                color: isActive ? 'var(--red)' : 'var(--gray-mid)',
                textDecoration: 'none',
                fontFamily: 'var(--font-ui)',
                fontSize: '11px',
                fontWeight: 'bold',
                letterSpacing: '0.1em',
                borderLeft: isActive ? '4px solid var(--red)' : '4px solid transparent',
                width: '100%',
                padding: '8px 0',
                transition: 'all 0.2s ease',
                outline: 'none'
              })}
            >
              <item.icon size={24} strokeWidth={1.5} />
              {item.label}
            </NavLink>
          ))}
        </nav>
        <button
          type="button"
          onClick={handleSignOut}
          style={{ marginTop: 'auto', background: 'none', border: 0, color: 'var(--gray-mid)', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px', cursor: 'pointer', fontFamily: 'var(--font-ui)', fontSize: '11px', fontWeight: 'bold', letterSpacing: '0.1em', padding: '12px' }}
        >
          <LogOut size={22} strokeWidth={1.5} />
          SIGN OUT
        </button>
      </aside>

      <main className="main-content">
        <Outlet />
      </main>

      {/* Mobile Bottom Nav */}
      <nav className="bottom-nav">
        {bottomNavItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            style={({ isActive }) => ({
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              color: isActive ? 'var(--gold)' : '#8B8B8B',
              borderTop: isActive ? '2px solid var(--gold)' : '2px solid transparent',
              textDecoration: 'none',
              minWidth: '44px',
              minHeight: '100%',
              outline: 'none',
              paddingTop: '2px' // offset the border visually
            })}
          >
            <item.icon size={24} strokeWidth={1.5} />
          </NavLink>
        ))}
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          style={{
            background: 'none',
            border: 'none',
            color: mobileMenuOpen ? 'var(--red)' : '#8B8B8B',
            minWidth: '44px',
            minHeight: '44px',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            cursor: 'pointer',
            padding: 0
          }}
        >
          <Menu size={24} strokeWidth={1.5} />
        </button>
      </nav>

      {/* Mobile Overlay Menu */}
      {mobileMenuOpen && (
        <div style={{
          position: 'fixed',
          top: 0, left: 0, width: '100%', height: 'calc(100% - 56px)',
          backgroundColor: 'var(--white)',
          zIndex: 999,
          padding: '24px',
          display: 'flex',
          flexDirection: 'column',
          gap: '24px'
        }}>
          <div style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', fontWeight: 'bold' }}>MENU</div>
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setMobileMenuOpen(false)}
              style={({ isActive }) => ({
                display: 'flex',
                alignItems: 'center',
                gap: '16px',
                color: isActive ? 'var(--red)' : 'var(--black)',
                textDecoration: 'none',
                fontFamily: 'var(--font-ui)',
                fontSize: '16px',
                fontWeight: 'bold',
                padding: '16px 0',
                borderBottom: '1px solid var(--gray-light)'
              })}
            >
              <item.icon size={24} strokeWidth={1.5} />
              {item.label}
            </NavLink>
          ))}
          <button
            type="button"
            onClick={handleSignOut}
            style={{ marginTop: 'auto', background: 'none', border: 0, color: 'var(--red)', display: 'flex', alignItems: 'center', gap: '16px', cursor: 'pointer', fontFamily: 'var(--font-ui)', fontSize: '16px', fontWeight: 'bold', padding: '16px 0' }}
          >
            <LogOut size={24} strokeWidth={1.5} />
            SIGN OUT
          </button>
        </div>
      )}

    </div>
  );
};

export default AppLayout;
