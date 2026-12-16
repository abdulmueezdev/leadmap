import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, Clock, HelpCircle } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';

const TopBar = ({ showMockBadge }) => {
  const navigate = useNavigate();
  const { signOut } = useAuth();

  const handleSignOut = async () => {
    await signOut();
    navigate('/login', { replace: true });
  };

  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      gap: '24px',
      marginBottom: '32px'
    }}>
      <div style={{ flex: 1, maxWidth: '600px' }}>
        <input 
          type="text"
          placeholder="SEARCH SIGNALS, LEADS, DRAFTS..."
          style={{
            width: '100%',
            height: '40px',
            backgroundColor: 'var(--white)',
            border: 'var(--border)',
            borderRadius: 0,
            padding: '0 14px',
            fontFamily: 'var(--font-body)',
            fontSize: '14px',
            outline: 'none',
            appearance: 'none'
          }}
          onFocus={(e) => { e.target.style.outline = '2px solid var(--red)'; e.target.style.outlineOffset = '2px'; }}
          onBlur={(e) => { e.target.style.outline = 'none'; }}
        />
      </div>
      {showMockBadge && (
        <div style={{
          backgroundColor: 'var(--gray-light)',
          color: 'var(--red)',
          border: '1px solid var(--red)',
          fontFamily: 'var(--font-ui)',
          fontSize: '10px',
          fontWeight: 'bold',
          padding: '4px 8px',
          letterSpacing: '0.05em',
          textTransform: 'uppercase'
        }}>
          DEMO MODE — BACKEND UNREACHABLE
        </div>
      )}
      <div style={{ display: 'flex', alignItems: 'center', gap: '24px' }}>
        <button aria-label="Notifications" style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer' }}>
          <Bell size={24} color="var(--black)" />
        </button>
        <button aria-label="Activity history" style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer' }}>
          <Clock size={24} color="var(--black)" />
        </button>
        <button aria-label="Help" style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer' }}>
          <HelpCircle size={24} color="var(--black)" />
        </button>
        <button 
          onClick={handleSignOut}
          style={{
          backgroundColor: 'var(--white)',
          border: 'var(--border-red)',
          color: 'var(--red)',
          fontFamily: 'var(--font-ui)',
          fontSize: '12px',
          fontWeight: '500',
          textTransform: 'uppercase',
          padding: '6px 16px',
          borderRadius: '9999px',
          cursor: 'pointer'
        }}>
          SIGN OUT
        </button>
      </div>
    </div>
  );
};

export default TopBar;
