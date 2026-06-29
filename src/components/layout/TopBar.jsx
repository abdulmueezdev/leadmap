import React from 'react';
import { Search, Bell, Clock, HelpCircle } from 'lucide-react';

const TopBar = () => {
  return (
    <header style={{
      height: '64px',
      borderBottom: 'var(--border)',
      display: 'flex',
      alignItems: 'center',
      padding: '0 24px',
      backgroundColor: 'var(--white)',
      justifyContent: 'space-between'
    }}>
      <div style={{ display: 'flex', alignItems: 'center', flexGrow: 1, maxWidth: '600px' }}>
        <Search size={20} style={{ color: 'var(--gray-mid)', marginRight: '12px' }} />
        <input 
          type="text" 
          placeholder="SEARCH SIGNALS, LEADS, DRAFTS..." 
          style={{
            width: '100%',
            border: 'none',
            outline: 'none',
            fontFamily: 'var(--font-ui)',
            fontSize: '14px',
            backgroundColor: 'transparent'
          }}
        />
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '24px' }}>
        <Bell size={24} style={{ color: 'var(--black)', cursor: 'pointer' }} />
        <Clock size={24} style={{ color: 'var(--black)', cursor: 'pointer' }} />
        <HelpCircle size={24} style={{ color: 'var(--black)', cursor: 'pointer' }} />
        
        <button style={{
          padding: '6px 16px',
          border: 'var(--border-red)',
          borderRadius: '9999px',
          color: 'var(--red)',
          fontFamily: 'var(--font-ui)',
          fontSize: '12px',
          fontWeight: '600',
          cursor: 'pointer',
          backgroundColor: 'transparent'
        }}>
          PROFILE
        </button>
      </div>
    </header>
  );
};

export default TopBar;
