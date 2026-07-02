import React from 'react';

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true };
  }

  componentDidCatch(error, errorInfo) {
    this.setState({ error, errorInfo });
    console.error('ErrorBoundary caught:', error);
    console.error('Component stack:', errorInfo.componentStack);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          minHeight: '100vh',
          backgroundColor: 'var(--white)',
          padding: '24px'
        }}>
          <div style={{
            border: '2px solid var(--red)',
            padding: '32px',
            maxWidth: '500px',
            width: '100%',
            backgroundColor: 'var(--white)',
            boxShadow: 'var(--shadow)'
          }}>
            <h1 style={{
              fontFamily: 'var(--font-heading)',
              fontSize: '48px',
              fontWeight: '800',
              textTransform: 'uppercase',
              color: 'var(--red)',
              margin: '0 0 16px 0',
              lineHeight: 1
            }}>
              SOMETHING WENT WRONG
            </h1>
            
            <p style={{
              fontFamily: 'var(--font-body)',
              fontSize: '16px',
              color: 'var(--black)',
              marginBottom: '32px'
            }}>
              The application encountered an unexpected error.
            </p>
            
            <button 
              onClick={() => window.location.reload()}
              style={{
                backgroundColor: 'var(--black)',
                color: 'var(--white)',
                fontFamily: 'var(--font-ui)',
                fontSize: '14px',
                fontWeight: '500',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
                padding: '12px 24px',
                border: 'none',
                cursor: 'pointer',
                width: '100%'
              }}
            >
              RELOAD PAGE
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
