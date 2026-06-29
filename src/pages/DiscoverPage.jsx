import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, MapPin, CheckCircle2, ArrowRight } from 'lucide-react';
import Input from '../components/ui/Input';
import Button from '../components/ui/Button';

const ProgressBar = ({ label, progress, isComplete }) => (
  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
    <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold', textTransform: 'uppercase' }}>
      <span>{label}</span>
      <span>{isComplete ? '100%' : `${progress}%`}</span>
    </div>
    <div style={{ width: '100%', height: '8px', backgroundColor: 'var(--gray-light)', border: 'var(--border)' }}>
      <div style={{ 
        width: `${isComplete ? 100 : progress}%`, 
        height: '100%', 
        backgroundColor: isComplete ? 'var(--green)' : 'var(--red)',
        transition: 'width 0.5s ease-out, background-color 0.3s'
      }} />
    </div>
  </div>
);

const DiscoverPage = () => {
  const [scanState, setScanState] = useState('idle'); // 'idle' | 'scanning' | 'complete'
  const [niche, setNiche] = useState('');
  const [city, setCity] = useState('');
  
  // Progress states
  const [gatheringProgress, setGatheringProgress] = useState(0);
  const [enrichingProgress, setEnrichingProgress] = useState(0);
  const [scoringProgress, setScoringProgress] = useState(0);

  const navigate = useNavigate();

  useEffect(() => {
    let gTimer, eTimer, sTimer;

    function startScoring() {
      sTimer = setInterval(() => {
        setScoringProgress(p => {
          if (p >= 100) {
            clearInterval(sTimer);
            setTimeout(() => setScanState('complete'), 500);
            return 100;
          }
          return p + 20;
        });
      }, 300);
    }

    function startEnriching() {
      eTimer = setInterval(() => {
        setEnrichingProgress(p => {
          if (p >= 100) {
            clearInterval(eTimer);
            startScoring();
            return 100;
          }
          return p + 20;
        });
      }, 300);
    }

    if (scanState === 'scanning') {
      gTimer = setInterval(() => {
        setGatheringProgress(p => {
          if (p >= 100) {
            clearInterval(gTimer);
            startEnriching();
            return 100;
          }
          return p + 20;
        });
      }, 300);
    }

    return () => {
      clearInterval(gTimer);
      clearInterval(eTimer);
      clearInterval(sTimer);
    };
  }, [scanState]);

  const handleStartScan = (e) => {
    e.preventDefault();
    if (!niche || !city) return;
    setScanState('scanning');
  };

  const handleMockData = () => {
    setNiche('Roofing');
    setCity('Austin, TX');
  };

  const resetScan = () => {
    setScanState('idle');
    setGatheringProgress(0);
    setEnrichingProgress(0);
    setScoringProgress(0);
    setNiche('');
    setCity('');
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '32px', maxWidth: '800px', margin: '0 auto' }}>
      
      <header>
        <h1 style={{ 
          fontFamily: 'var(--font-heading)', 
          fontSize: '48px', 
          fontWeight: 800, 
          textTransform: 'uppercase',
          lineHeight: 1.1 
        }}>
          SCAN ANY CITY.<br/>DECODE EVERY LEAD.
        </h1>
      </header>

      <div style={{
        backgroundColor: 'var(--white)',
        border: 'var(--border)',
        padding: '32px',
        display: 'flex',
        flexDirection: 'column',
        gap: '32px'
      }}>
        {scanState === 'idle' && (
          <form onSubmit={handleStartScan} style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <Input 
                label="Target Niche" 
                placeholder="e.g. Roofing, Restaurants, Plumbers" 
                icon={Search} 
                value={niche}
                onChange={(e) => setNiche(e.target.value)}
                required
              />
              <Input 
                label="Target City" 
                placeholder="e.g. Austin, TX" 
                icon={MapPin} 
                value={city}
                onChange={(e) => setCity(e.target.value)}
                required
              />
            </div>
            
            <div style={{ display: 'flex', gap: '16px', marginTop: '16px' }}>
              <Button type="submit" variant="primary" size="lg" style={{ flex: 1, display: 'flex', gap: '8px' }}>
                START SCAN <ArrowRight size={20} />
              </Button>
              <Button type="button" variant="outline" size="lg" onClick={handleMockData}>
                USE MOCK DATA
              </Button>
            </div>
          </form>
        )}

        {scanState === 'scanning' && (
          <div aria-live="polite" style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px', textTransform: 'uppercase' }}>
              SCAN IN PROGRESS
            </h2>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <ProgressBar label="1. GATHERING PLACES" progress={gatheringProgress} isComplete={gatheringProgress === 100} />
              <ProgressBar label="2. ENRICHING DATA" progress={enrichingProgress} isComplete={enrichingProgress === 100} />
              <ProgressBar label="3. SCORING LEADS" progress={scoringProgress} isComplete={scoringProgress === 100} />
            </div>
          </div>
        )}

        {scanState === 'complete' && (
          <div aria-live="polite" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '24px', textAlign: 'center', padding: '32px 0' }}>
            <CheckCircle2 size={64} color="var(--green)" />
            <div>
              <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', textTransform: 'uppercase', color: 'var(--green)' }}>
                SCAN COMPLETE
              </h2>
              <p style={{ fontFamily: 'var(--font-ui)', fontSize: '16px', fontWeight: 'bold', marginTop: '8px' }}>
                Found 23 businesses &middot; 8 high-priority leads
              </p>
            </div>
            <div style={{ display: 'flex', gap: '16px', marginTop: '16px', width: '100%' }}>
              <Button onClick={() => navigate('/leads')} variant="primary" size="lg" style={{ flex: 1 }}>
                VIEW LEADS
              </Button>
              <Button onClick={resetScan} variant="outline" size="lg" style={{ flex: 1 }}>
                RUN ANOTHER SCAN
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default DiscoverPage;
