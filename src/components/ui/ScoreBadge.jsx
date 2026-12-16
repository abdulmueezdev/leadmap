import React from 'react';

const ScoreBadge = ({ score, size = 'default' }) => {
  const knownScore = typeof score === 'number';
  const isHigh = knownScore && score >= 75;
  const color = !knownScore ? 'var(--gray-mid)' : (isHigh ? 'var(--green)' : (score >= 50 ? 'var(--gold)' : 'var(--red)'));
  
  const isLg = size === 'lg';
  const width = isLg ? '64px' : '32px';
  const height = isLg ? '48px' : '32px';
  const fontSize = isLg ? '22px' : '16px';
  const tier = !knownScore ? 'Unknown score' : (isHigh ? 'High' : (score >= 50 ? 'Medium' : 'Low'));

  return (
    <div style={{
      display: 'inline-flex',
      alignItems: 'center',
      justifyContent: 'center',
      width,
      height,
      backgroundColor: 'var(--white)',
      border: `2px solid ${color}`,
      color: 'var(--black)',
      fontFamily: 'var(--font-heading)',
      fontSize,
      fontWeight: 'bold',
      position: 'relative',
    }}
      className={isHigh ? 'score-badge--high' : undefined}
      data-testid="score-badge"
      aria-label={`${tier}${knownScore ? ` score ${score}` : ''}`}
      title={`${tier}${knownScore ? ` score ${score}` : ''}`}
    >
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
      <span style={{ position: 'relative', zIndex: 1 }}>{knownScore ? score : '—'}</span>
    </div>
  );
};

export default ScoreBadge;
