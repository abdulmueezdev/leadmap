import React, { useState, useEffect } from 'react';
import { Search, MapPin, CheckCircle2 } from 'lucide-react';
import Input from '../components/ui/Input';
import Button from '../components/ui/Button';

const ProgressBar = ({ label, progress }) => (
  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
    <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: '500', textTransform: 'uppercase' }}>
      <span>{label}</span>
      <span>{progress}%</span>
    </div>
    <div style={{ width: '100%', height: '8px', backgroundColor: 'var(--gray-light)', border: 'var(--border)' }}>
      <div style={{ 
        width: `${progress}%`, 
        height: '100%', 
        backgroundColor: 'var(--black)',
        transition: 'width 0.3s ease-out'
      }} />
    </div>
  </div>
);

const DiscoverPage = () => {
  const [niche, setNiche] = useState('');
  const [city, setCity] = useState('');
  
  // 'idle' | 'scanning' | 'complete'
  const [scanState, setScanState] = useState('idle');
  
  const [prog1, setProg1] = useState(0);
  const [prog2, setProg2] = useState(0);
  const [prog3, setProg3] = useState(0);

  useEffect(() => {
    let interval;
    if (scanState === 'scanning') {
      interval = setInterval(() => {
        setProg1(p1 => {
          if (p1 < 100) return Math.min(p1 + 25, 100);
          setProg2(p2 => {
            if (p2 < 100) return Math.min(p2 + 20, 100);
            setProg3(p3 => {
              if (p3 < 100) return Math.min(p3 + 30, 100);
              clearInterval(interval);
              setScanState('complete');
              return 100;
            });
            return 100;
          });
          return 100;
        });
      }, 1500);
    }
    return () => clearInterval(interval);
  }, [scanState]);

  const handleStartScan = () => {
    if (!niche || !city) return;
    setScanState('scanning');
    setProg1(0); setProg2(0); setProg3(0);
  };

  const handleCancelScan = () => {
    setScanState('idle');
    setProg1(0); setProg2(0); setProg3(0);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '48px', maxWidth: '800px', margin: '0 auto', paddingTop: '48px' }}>
      
      <header style={{ textAlign: 'center' }}>
        <h1 style={{ 
          fontFamily: 'var(--font-heading)', 
          fontSize: '48px', 
          fontWeight: '800', 
          textTransform: 'uppercase', 
          margin: 0, 
          lineHeight: 1 
        }}>
          SCAN ANY CITY. DECODE EVERY LEAD.
        </h1>
      </header>

      {scanState === 'idle' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <Input 
              label="TARGET NICHE" 
              placeholder="e.g. roofers, plumbers, dentists" 
              icon={Search}
              value={niche}
              onChange={(e) => setNiche(e.target.value)}
            />
            <Input 
              label="TARGET CITY" 
              placeholder="e.g. Chicago, IL" 
              icon={MapPin}
              value={city}
              onChange={(e) => setCity(e.target.value)}
            />
          </div>
          
          <div style={{ display: 'flex', gap: '16px', marginTop: '16px' }}>
            <Button 
              variant="primary" 
              onClick={handleStartScan}
              style={{ flex: 1, height: '56px', fontSize: '14px' }}
            >
              START SCAN &rarr;
            </Button>
            <Button 
              variant="outline" 
              style={{ flex: 1, height: '56px', fontSize: '14px' }}
            >
              USE MOCK DATA
            </Button>
          </div>
        </div>
      )}

      {scanState === 'scanning' && (
        <div 
          aria-live="polite"
          style={{ 
            backgroundColor: 'var(--white)',
            border: 'var(--border)',
            padding: '32px',
            display: 'flex',
            flexDirection: 'column',
            gap: '32px'
          }}
        >
          <ProgressBar label="1 &middot; GATHERING BUSINESSES" progress={prog1} />
          <ProgressBar label="2 &middot; ENRICHING PROFILES" progress={prog2} />
          <ProgressBar label="3 &middot; SCORING LEADS" progress={prog3} />

          <button 
            onClick={handleCancelScan}
            style={{
              background: 'none',
              border: 'none',
              color: 'var(--red)',
              fontFamily: 'var(--font-ui)',
              fontSize: '12px',
              fontWeight: '500',
              textTransform: 'uppercase',
              cursor: 'pointer',
              alignSelf: 'center',
              marginTop: '16px'
            }}
          >
            [CANCEL SCAN]
          </button>
        </div>
      )}

      {scanState === 'complete' && (
        <div style={{ 
          backgroundColor: 'var(--white)',
          border: 'var(--border)',
          padding: '48px 32px',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: '24px',
          textAlign: 'center'
        }}>
          <CheckCircle2 size={64} color="var(--green)" />
          <div>
            <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', margin: '0 0 8px 0' }}>SCAN COMPLETE</h2>
            <p style={{ fontFamily: 'var(--font-body)', fontSize: '16px', color: 'var(--gray-dark)' }}>
              Found 23 businesses &middot; <strong style={{ color: 'var(--black)' }}>8 high-priority leads</strong>
            </p>
          </div>
          <div style={{ display: 'flex', gap: '16px', marginTop: '8px' }}>
            <Button variant="primary" onClick={() => window.location.href='/leads'}>
              VIEW LEADS
            </Button>
            <Button variant="outline" onClick={() => setScanState('idle')}>
              NEW SCAN
            </Button>
          </div>
        </div>
      )}

    </div>
  );
};

export default DiscoverPage;
