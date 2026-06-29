import React from 'react';
import { TriangleAlert } from 'lucide-react';

const SignalChip = ({ signals = [] }) => {
  if (!signals || signals.length === 0) return null;

  const visibleSignals = signals.slice(0, 3);
  const overflowCount = signals.length - 3;

  return (
    <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
      {visibleSignals.map((sig, i) => (
        <div key={i} style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: '4px',
          padding: '4px 8px',
          backgroundColor: 'var(--white)',
          border: 'var(--border)',
          fontFamily: 'var(--font-ui)',
          fontSize: '10px',
          fontWeight: 'bold',
          textTransform: 'uppercase',
          letterSpacing: '0.05em'
        }}>
          <TriangleAlert size={12} color="var(--gold)" />
          {sig}
        </div>
      ))}
      {overflowCount > 0 && (
        <div style={{
          padding: '4px 8px',
          backgroundColor: 'var(--gray-light)',
          border: 'var(--border)',
          fontFamily: 'var(--font-ui)',
          fontSize: '10px',
          fontWeight: 'bold'
        }}>
          +{overflowCount} MORE
        </div>
      )}
    </div>
  );
};

export default SignalChip;
