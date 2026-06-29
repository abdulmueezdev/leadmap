import React from 'react';

const ScoreBadge = ({ score, large = false }) => {
  const isHigh = score >= 75;
  const isMid = score >= 40 && score < 75;
  
  const variant = isHigh ? 'high' : isMid ? 'mid' : 'low';
  const labels = { high: 'HIGH', mid: 'MED', low: 'LOW' };
  
  const variantStyles = {
    high: {
      color: 'var(--red)',
      backgroundColor: 'var(--red-dim)',
      border: 'var(--border-red)',
    },
    mid: {
      color: 'var(--gold)',
      backgroundColor: 'var(--gold-dim)',
      border: 'var(--border-gold)',
    },
    low: {
      color: 'var(--green)',
      backgroundColor: 'var(--green-dim)',
      border: '2px solid var(--green)',
    }
  };

  const containerStyle = {
    display: 'inline-flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    padding: large ? '12px 24px' : '6px 12px',
    borderRadius: 'var(--radius-none)',
    ...variantStyles[variant]
  };

  return (
    <div 
      className={`score-badge ${isHigh ? 'score-badge--high' : ''}`}
      style={containerStyle}
      data-testid="score-badge"
    >
      <span style={{
        fontFamily: 'var(--font-display)',
        fontSize: large ? '36px' : '20px',
        fontWeight: 'bold',
        lineHeight: 1
      }}>
        {score}
      </span>
      <span style={{
        fontFamily: 'var(--font-ui)',
        fontSize: large ? '14px' : '10px',
        fontWeight: '600',
        letterSpacing: '0.05em',
        marginTop: '2px'
      }}>
        {labels[variant]}
      </span>
    </div>
  );
};

export default ScoreBadge;
