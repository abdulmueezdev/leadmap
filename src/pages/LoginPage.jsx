import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Button from '../components/ui/Button';
import Input from '../components/ui/Input';
import { Mail, Lock } from 'lucide-react';

const LoginPage = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isSignIn, setIsSignIn] = useState(true);
  const navigate = useNavigate();

  const handleLogin = (e) => {
    e.preventDefault();
    console.log("Mock logging in with:", email, password);
    localStorage.setItem('leadmap_mock_auth', 'mock-token');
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
    }}>
      {/* Bento Grid Layout */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(12, 1fr)',
        gap: '24px',
        maxWidth: '1200px',
        width: '100%'
      }}>
        {/* Left branding block */}
        <div style={{
          gridColumn: 'span 7',
          backgroundColor: 'var(--black)',
          padding: '64px',
          color: 'var(--white)',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          border: 'var(--border)'
        }}>
          <div>
            <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '80px', lineHeight: 1 }}>LEADMAP</h1>
            <p style={{ fontFamily: 'var(--font-ui)', fontSize: '24px', letterSpacing: '0.1em', marginTop: '16px', color: 'var(--gray-mid)' }}>
              GET LEADS.
            </p>
          </div>
          <div style={{ width: '100px', height: '10px', backgroundColor: 'var(--gold)' }} />
        </div>

        {/* Right login block */}
        <div style={{
          gridColumn: 'span 5',
          backgroundColor: 'var(--white)',
          padding: '48px',
          border: 'var(--border)',
          display: 'flex',
          flexDirection: 'column',
          gap: '32px'
        }}>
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

          <form onSubmit={handleLogin} style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            <Input 
              label="WORK EMAIL" 
              type="email" 
              placeholder="operator@company.com" 
              icon={Mail} 
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
            <Input 
              label="ACCESS CODE" 
              type="password" 
              placeholder="••••••••" 
              icon={Lock} 
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
            <Button type="submit" variant="primary" size="lg" style={{ width: '100%', marginTop: '16px', backgroundColor: 'var(--red)' }}>
              ENTER
            </Button>
          </form>

          {/* Footer bar simulating the gold scan any block */}
          <div style={{
            marginTop: 'auto',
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
            SCAN ANY
          </div>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
