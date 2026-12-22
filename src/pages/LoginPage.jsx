import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Input from '../components/ui/Input';
import { Mail, Lock } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';

const LoginPage = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isSignIn, setIsSignIn] = useState(true);
  
  // Error state
  const [isError, setIsError] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [buttonText, setButtonText] = useState('ENTER');

  const navigate = useNavigate();
  const { signIn, signUp } = useAuth();

  const handleLogin = async (e) => {
    e.preventDefault();
    let result;
    
    if (isSignIn) {
      result = await signIn(email, password);
    } else {
      result = await signUp(email, password);
    }

    if (result.error) {
      setIsError(true);
      setErrorMessage(result.error.message || 'INVALID CREDENTIALS');
      setButtonText('TRY AGAIN');
      setTimeout(() => {
        setIsError(false);
        setErrorMessage('');
        setButtonText('ENTER');
      }, 5000);
      return;
    }
    
    // If sign up succeeded but email confirmation is required, there might be no session
    if (!isSignIn && !result.data?.session) {
      setIsError(true);
      setErrorMessage('Check your email for the confirmation link!');
      setButtonText('EMAIL SENT');
      setTimeout(() => {
        setIsError(false);
        setErrorMessage('');
        setButtonText('ENTER');
      }, 5000);
      return;
    }
    
    navigate('/');
  };

  return (
    <div style={{
      minHeight: '100vh',
      backgroundColor: 'var(--white)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '24px'
    }} className="login-page">
      {/* Bento Grid Layout */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(12, 1fr)',
        gridTemplateRows: 'auto auto',
        gap: '24px',
        maxWidth: '1200px',
        width: '100%'
      }} className="login-grid">
        {/* Top Left branding block */}
        <div style={{
          gridColumn: 'span 7',
          backgroundColor: 'var(--black)',
          padding: '64px',
          color: 'var(--white)',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          border: 'var(--border)',
          minHeight: '400px'
        }} className="login-brand">
          <div>
            <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '80px', lineHeight: 1 }}>LEADMAP</h1>
            <p style={{ fontFamily: 'var(--font-ui)', fontSize: '24px', letterSpacing: '0.1em', marginTop: '16px', color: 'var(--gray-mid)' }}>
              GET LEADS.
            </p>
          </div>
          <div style={{ width: '100px', height: '10px', backgroundColor: 'var(--gold)' }} />
        </div>

        {/* Right login block (spans 2 rows) */}
        <div style={{
          gridColumn: 'span 5',
          gridRow: 'span 2',
          backgroundColor: 'var(--white)',
          padding: '48px',
          border: 'var(--border)',
          display: 'flex',
          flexDirection: 'column',
          gap: '32px'
        }} className="login-panel">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px' }}>{isSignIn ? 'AUTHORIZATION' : 'REGISTRATION'}</h2>
              <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-dark)', marginTop: '8px' }}>
                ACCESS SECURE TERMINAL
              </p>
            </div>
            <button 
              type="button"
              onClick={() => setIsSignIn(!isSignIn)}
              style={{
                background: 'none',
                border: 'none',
                color: 'var(--red)',
                fontFamily: 'var(--font-ui)',
                fontSize: '12px',
                fontWeight: 'bold',
                cursor: 'pointer',
                textDecoration: 'underline'
              }}
            >
              {isSignIn ? 'SIGN UP' : 'SIGN IN'}
            </button>
          </div>

          <form onSubmit={handleLogin} style={{ display: 'flex', flexDirection: 'column', gap: '24px', flex: 1 }}>
            <Input 
              label="WORK EMAIL" 
              type="email" 
              placeholder="operator@example.com"
              icon={Mail} 
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="username"
            />
            <Input 
              label="ACCESS CODE" 
              type="password" 
              placeholder="••••••••" 
              icon={Lock} 
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              autoComplete="current-password"
            />
            
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '-16px' }}>
              <button
                type="button"
                onClick={() => navigate('/reset-password')}
                style={{ 
                  background: 'none', 
                  border: 'none', 
                  color: 'var(--gray-mid)', 
                  fontFamily: 'var(--font-ui)', 
                  fontSize: '11px', 
                  textDecoration: 'underline', 
                  cursor: 'pointer' 
                }}
              >
                FORGOT PASSWORD?
              </button>
            </div>

            <div style={{ marginTop: 'auto', display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <button 
                type="submit" 
                style={{ 
                  width: '100%', 
                  backgroundColor: 'var(--red)',
                  color: 'var(--white)',
                  fontFamily: 'var(--font-ui)',
                  fontSize: '16px',
                  fontWeight: 'bold',
                  letterSpacing: '0.05em',
                  padding: '16px',
                  border: isError ? '2px solid var(--red)' : '2px solid var(--black)',
                  cursor: 'pointer',
                  transition: 'all 0.2s ease'
                }}
                className="login-submit"
              >
                {buttonText}
              </button>
              {isError && (
                <div style={{ 
                  fontFamily: 'var(--font-ui)', 
                  fontSize: '12px', 
                  fontWeight: '500', 
                  textTransform: 'uppercase', 
                  color: 'var(--red)',
                  textAlign: 'center'
                }}>
                  {errorMessage || 'INVALID CREDENTIALS'}
                </div>
              )}
            </div>
          </form>

          {/* Footer bar simulating the gold scan any block */}
          <div style={{
            padding: '16px',
            backgroundColor: 'var(--gold)',
            border: 'var(--border)',
            color: 'var(--black)',
            fontFamily: 'var(--font-ui)',
            fontSize: '12px',
            fontWeight: 'bold',
            textAlign: 'center',
            letterSpacing: '0.1em'
          }}>
            YOUR BUSINESS RESEARCH WORKSPACE
          </div>
        </div>

        {/* Bottom Left Status Panel */}
        <div style={{
          gridColumn: 'span 7',
          backgroundColor: 'var(--gray-dark)', // #2A2A2A roughly or exactly if I use hardcoded #2A2A2A
          padding: '24px',
          border: 'var(--border)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          color: 'var(--white)'
        }} className="login-status">
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <div style={{
              width: '12px',
              height: '12px',
              borderRadius: '50%',
              backgroundColor: 'var(--green)',
              border: '2px solid var(--black)'
            }} />
            <span style={{ 
              fontFamily: 'var(--font-ui)', 
              fontSize: '12px', 
              fontWeight: '500', 
              textTransform: 'uppercase',
              letterSpacing: '0.05em'
            }}>
              PRIVATE WORKSPACE
            </span>
          </div>
          <div style={{ 
            fontFamily: 'var(--font-body)', 
            fontSize: '12px', 
            color: 'var(--gray-mid)' 
          }}>
            Access is limited to your account
          </div>
        </div>

      </div>
    </div>
  );
};

export default LoginPage;
