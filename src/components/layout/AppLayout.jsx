import React from 'react'
import { Outlet, NavLink } from 'react-router-dom'
import { LayoutDashboard, Compass, Users, FileText, Settings, ShieldAlert, Download } from 'lucide-react'

const AppLayout = () => {
  const navItems = [
    { to: '/', icon: LayoutDashboard, label: 'DASHBOARD' },
    { to: '/discover', icon: Compass, label: 'DISCOVER' },
    { to: '/leads', icon: Users, label: 'LEADS' },
    { to: '/rules', icon: FileText, label: 'RULES' },
    { to: '/suppression', icon: ShieldAlert, label: 'SUPPRESSION' },
    { to: '/exports', icon: Download, label: 'EXPORTS' },
    { to: '/settings', icon: Settings, label: 'SETTINGS' },
  ];

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: 'var(--white)' }}>
      <aside style={{
        width: '150px',
        backgroundColor: 'var(--black)',
        borderRight: 'var(--border)',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        padding: '24px 0'
      }}>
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
      </aside>
      <main style={{ flex: 1, padding: '32px', overflowY: 'auto' }}>
        <Outlet />
      </main>
    </div>
  )
}

export default AppLayout
