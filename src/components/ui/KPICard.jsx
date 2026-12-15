import React, { useState, useEffect } from 'react';

const useCountUp = (endValue, duration = 800) => {
  const [count, setCount] = useState(0);

  useEffect(() => {
    let startTime = null;
    let animationFrame;

    const animate = (currentTime) => {
      if (startTime === null) startTime = currentTime;
      const progress = Math.min((currentTime - startTime) / duration, 1);
      
      // easeOutExpo
      const easeProgress = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
      
      setCount(Math.floor(easeProgress * endValue));

      if (progress < 1) {
        animationFrame = requestAnimationFrame(animate);
      }
    };

    animationFrame = requestAnimationFrame(animate);

    return () => cancelAnimationFrame(animationFrame);
  }, [endValue, duration]);

  return count;
};

const KPICard = ({ label, value, variant = 'default' }) => {
  const displayValue = useCountUp(value, 800);

  const variants = {
    default: {
      backgroundColor: 'var(--white)',
      color: 'var(--black)',
      borderColor: 'var(--black)'
    },
    red: {
      backgroundColor: 'var(--red)',
      color: 'var(--white)',
      borderColor: 'var(--black)'
    },
    'red-accent': {
      backgroundColor: 'var(--white)',
      color: 'var(--red)',
      borderColor: 'var(--black)'
    },
    green: {
      backgroundColor: 'var(--green)',
      color: 'var(--black)',
      borderColor: 'var(--black)'
    }
  };

  const currentVariant = variants[variant] || variants.default;

  return (
    <div style={{
      ...currentVariant,
      border: `2px solid ${currentVariant.borderColor}`,
      borderRadius: 'var(--radius-none)',
      padding: '20px 24px',
      display: 'flex',
      flexDirection: 'column',
      gap: '8px'
    }} data-testid="kpi-card">
      <span style={{
        fontFamily: 'var(--font-ui)',
        fontSize: '12px',
        fontWeight: '600',
        textTransform: 'uppercase',
        letterSpacing: '0.05em',
        color: variant === 'red' ? 'var(--white)' : 'var(--gray-dark)'
      }}>
        {label}
      </span>
      <span style={{
        fontFamily: 'var(--font-display)',
        fontSize: '56px',
        fontWeight: 'bold',
        lineHeight: 1
      }}>
        {displayValue}
      </span>
    </div>
  );
};

export default KPICard;
