import React from 'react';
import Button from '../components/ui/Button';
import Input from '../components/ui/Input';
import { Mail, Lock } from 'lucide-react';

const LoginPage = () => {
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
            <h1 style={{ fontSize: '80px', lineHeight: 1 }}>LEADMAP</h1>
            <p style={{ fontFamily: 'var(--font-ui)', fontSize: '24px', letterSpacing: '0.1em', marginTop: '16px', color: 'var(--gray-mid)' }}>
              SALES INTELLIGENCE ENGINE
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
          <div>
            <h2 style={{ fontSize: '32px' }}>AUTHORIZATION</h2>
            <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-dark)', marginTop: '8px' }}>
              ACCESS SECURE TERMINAL
            </p>
          </div>

          <form style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            <Input 
              label="WORK EMAIL" 
              type="email" 
              placeholder="operator@company.com" 
              icon={Mail} 
            />
            <Input 
              label="ACCESS CODE" 
              type="password" 
              placeholder="••••••••" 
              icon={Lock} 
            />
            <Button variant="primary" size="lg" style={{ width: '100%', marginTop: '16px' }}>
              ENTER
            </Button>
          </form>

          {/* Footer bar simulating the gold scan any block */}
          <div style={{
            marginTop: 'auto',
            padding: '16px',
            backgroundColor: 'var(--gold-dim)',
            border: 'var(--border-gold)',
            color: 'var(--black)',
            fontFamily: 'var(--font-ui)',
            fontSize: '12px',
            fontWeight: 'bold',
            textAlign: 'center',
            letterSpacing: '0.1em'
          }}>
            RESTRICTED ACCESS
          </div>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
