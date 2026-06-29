import React from 'react';

const ScoreBadge = ({ score }) => {
  const isHigh = score >= 75;
  const color = isHigh ? 'var(--green)' : (score >= 50 ? 'var(--gold)' : 'var(--red)');
  
  return (
    <div style={{
      display: 'inline-flex',
      alignItems: 'center',
      justifyContent: 'center',
      width: '32px',
      height: '32px',
      backgroundColor: 'var(--white)',
      border: `2px solid ${color}`,
      color: 'var(--black)',
      fontFamily: 'var(--font-heading)',
      fontSize: '16px',
      fontWeight: 'bold',
      position: 'relative',
    }}>
      {isHigh && (
        <div style={{
          position: 'absolute',
          inset: '-4px',
          border: `2px solid ${color}`,
          animation: 'pulse-ring 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
          zIndex: 0
        }}>
          <style>
            {`
              @keyframes pulse-ring {
                0% { transform: scale(1); opacity: 1; }
                100% { transform: scale(1.5); opacity: 0; }
              }
            `}
          </style>
        </div>
      )}
      <span style={{ position: 'relative', zIndex: 1 }}>{score}</span>
    </div>
  );
};

export default ScoreBadge;
