import React from 'react';
import { NavLink } from 'react-router-dom';
import { LayoutDashboard, Users, TrendingUp, Radio, Settings } from 'lucide-react';

const navItems = [
  { label: 'DASHBOARD', icon: LayoutDashboard, path: '/' },
  { label: 'LEADS', icon: Users, path: '/leads' },
  { label: 'INTELLIGENCE', icon: TrendingUp, path: '/rules' },
  { label: 'SIGNALS', icon: Radio, path: '/discover' },
];

const Sidebar = () => {
  return (
    <aside style={{
      width: '150px',
      height: '100vh',
      position: 'fixed',
      left: 0,
      top: 0,
      backgroundColor: 'var(--black)',
      display: 'flex',
      flexDirection: 'column',
      borderRight: 'var(--border)'
    }}>
      <div style={{
        padding: '24px 16px',
        display: 'flex',
        alignItems: 'center',
        gap: '8px'
      }}>
        <div style={{
          width: '24px',
          height: '24px',
          backgroundColor: 'var(--red)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: 'var(--white)',
          fontFamily: 'var(--font-display)',
          fontWeight: 'bold',
          fontSize: '16px'
        }}>
          L
        </div>
        <div style={{
          display: 'flex',
          flexDirection: 'column'
        }}>
          <span style={{ color: 'var(--white)', fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold' }}>LEADMAP</span>
          <span style={{ color: 'var(--red)', fontFamily: 'var(--font-ui)', fontSize: '8px', letterSpacing: '0.05em' }}>SALES INTEL</span>
        </div>
      </div>

      <nav style={{ display: 'flex', flexDirection: 'column', marginTop: '24px', flexGrow: 1 }}>
        {navItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            style={({ isActive }) => ({
              display: 'flex',
              alignItems: 'center',
              gap: '12px',
              padding: '12px 16px',
              color: 'var(--white)',
              fontFamily: 'var(--font-ui)',
              fontSize: '12px',
              fontWeight: '500',
              letterSpacing: '0.1em',
              textDecoration: 'none',
              borderLeft: isActive ? '3px solid var(--red)' : '3px solid transparent',
              backgroundColor: isActive ? 'rgba(232,64,64,0.15)' : 'transparent',
            })}
          >
            <item.icon size={16} />
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div style={{ marginTop: 'auto' }}>
        <NavLink
          to="/settings"
          style={({ isActive }) => ({
            display: 'flex',
            alignItems: 'center',
            gap: '12px',
            padding: '12px 16px 24px 16px',
            color: 'var(--white)',
            fontFamily: 'var(--font-ui)',
            fontSize: '12px',
            fontWeight: '500',
            letterSpacing: '0.1em',
            textDecoration: 'none',
            borderLeft: isActive ? '3px solid var(--red)' : '3px solid transparent',
            backgroundColor: isActive ? 'rgba(232,64,64,0.15)' : 'transparent',
          })}
        >
          <Settings size={16} />
          SETTINGS
        </NavLink>
      </div>
    </aside>
  );
};

export default Sidebar;
