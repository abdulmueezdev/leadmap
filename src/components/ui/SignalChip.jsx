import React from 'react';
import { AlertTriangle } from 'lucide-react';

const SignalChip = ({ label }) => {
  return (
    <div style={{
      display: 'inline-flex',
      alignItems: 'center',
      gap: '6px',
      padding: '4px 8px',
      backgroundColor: 'var(--gray-light)',
      border: '1px solid var(--black)',
      borderRadius: 'var(--radius-none)',
      fontFamily: 'var(--font-ui)',
      fontSize: '10px',
      fontWeight: '600',
      textTransform: 'uppercase',
      letterSpacing: '0.05em',
      whiteSpace: 'nowrap'
    }}>
      <AlertTriangle size={12} style={{ color: 'var(--gold)' }} />
      <span>{label}</span>
    </div>
  );
};

export default SignalChip;
