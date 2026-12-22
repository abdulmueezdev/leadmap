import React, { useId } from 'react';

const Input = React.forwardRef(({ 
  className = '', 
  label,
  icon: Icon,
  error,
  id,
  ...props 
}, ref) => {
  const generatedId = useId();
  const inputId = id || generatedId;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }} className={className}>
      {label && (
        <label style={{
          fontFamily: 'var(--font-ui)',
          fontSize: '12px',
          fontWeight: '600',
          textTransform: 'uppercase',
          letterSpacing: '0.05em',
        }} htmlFor={inputId}>
          {label}
        </label>
      )}
      <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
        {Icon && (
          <div style={{ position: 'absolute', left: '12px', color: 'var(--gray-mid)', display: 'flex' }}>
            <Icon size={18} />
          </div>
        )}
        <input
          ref={ref}
          id={inputId}
          style={{
            width: '100%',
            fontFamily: 'var(--font-body)',
            fontSize: '14px',
            padding: Icon ? '12px 12px 12px 40px' : '12px 16px',
            border: error ? 'var(--border-red)' : 'var(--border)',
            borderRadius: 'var(--radius-none)',
            backgroundColor: 'var(--gray-light)',
            color: 'var(--black)',
          }}
          {...props}
        />
      </div>
      {error && (
        <span style={{ color: 'var(--red)', fontSize: '12px', fontFamily: 'var(--font-ui)' }}>
          {error}
        </span>
      )}
    </div>
  );
});

Input.displayName = 'Input';

export default Input;
