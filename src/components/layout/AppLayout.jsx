import React, { useEffect, useState } from 'react';
import { Outlet } from 'react-router-dom';
import Sidebar from './Sidebar';
import TopBar from './TopBar';

const AppLayout = () => {
  const [show, setShow] = useState(false);

  useEffect(() => {
    setShow(true);
  }, []);

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: 'var(--white)' }}>
      {/* Desktop Sidebar */}
      <div className="sidebar-container" style={{ width: '150px', flexShrink: 0 }}>
        <Sidebar />
      </div>

      {/* Main Content Area */}
      <div style={{
        flexGrow: 1,
        display: 'flex',
        flexDirection: 'column',
        opacity: show ? 1 : 0,
        transition: 'opacity 200ms ease'
      }}>
        <TopBar />
        <main style={{ padding: '32px', flexGrow: 1, overflowY: 'auto' }}>
          <Outlet />
        </main>
      </div>

      {/* Mobile Bottom Nav - to be implemented with media queries in global.css */}
      <div className="mobile-bottom-nav" style={{ display: 'none' }}>
        {/* Placeholder for mobile nav */}
      </div>
    </div>
  );
};

export default AppLayout;
