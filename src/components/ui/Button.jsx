import React from 'react';

const Button = React.forwardRef(({ 
  className = '', 
  variant = 'primary', 
  size = 'default', 
  style = {},
  children, 
  ...props 
}, ref) => {
  const baseStyle = {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    fontFamily: 'var(--font-ui)',
    fontWeight: '600',
    textTransform: 'uppercase',
    letterSpacing: '0.05em',
    cursor: 'pointer',
    transition: 'all 0.2s',
    border: 'var(--border)',
    borderRadius: 'var(--radius-none)',
  };

  const variants = {
    primary: {
      backgroundColor: 'var(--red)',
      color: 'var(--white)',
    },
    secondary: {
      backgroundColor: 'var(--gold)',
      color: 'var(--black)',
    },
    outline: {
      backgroundColor: 'var(--white)',
      color: 'var(--black)',
    },
    ghost: {
      backgroundColor: 'transparent',
      color: 'var(--black)',
      border: '2px solid transparent',
    },
    destructive: {
      backgroundColor: 'var(--black)',
      color: 'var(--red)',
      border: 'var(--border-red)',
    }
  };

  const sizes = {
    default: { padding: '12px 24px', fontSize: '14px' },
    sm: { padding: '8px 16px', fontSize: '12px' },
    lg: { padding: '16px 32px', fontSize: '16px' },
    icon: { padding: '8px', width: '40px', height: '40px' }
  };

  const combinedStyle = {
    ...baseStyle,
    ...variants[variant],
    ...sizes[size],
    ...style
  };

  return (
    <button 
      ref={ref}
      style={combinedStyle}
      className={className}
      {...props}
    >
      {children}
    </button>
  );
});

Button.displayName = 'Button';

export default Button;
