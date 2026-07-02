import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, MapPin, CheckCircle2, AlertTriangle, ChevronDown } from 'lucide-react';
import Input from '../components/ui/Input';
import Button from '../components/ui/Button';
import { useStartScan, useScanProgress, useCancelScan } from '../hooks/useScan';
import { MOCK_LEADS_DATA } from '../lib/mockData';

const NICHE_OPTIONS = [
  { value: 'Restaurants', label: 'Restaurants', icon: '🍽️' },
  { value: 'Plumbers', label: 'Plumbers', icon: '🔧' },
  { value: 'Dentists', label: 'Dentists', icon: '🦷' },
  { value: 'Roofers', label: 'Roofers', icon: '🏠' },
  { value: 'Coffee Shops', label: 'Coffee Shops', icon: '☕' },
  { value: 'Gyms', label: 'Gyms & Fitness', icon: '💪' },
  { value: 'Lawyers', label: 'Lawyers', icon: '⚖️' },
  { value: 'Electricians', label: 'Electricians', icon: '⚡' },
  { value: 'Auto Repair', label: 'Auto Repair', icon: '🚗' },
  { value: 'custom', label: 'Custom...', icon: '✏️' },
];

const COUNTRY_OPTIONS = [
  { value: 'Pakistan', label: 'Pakistan', cities: ['Lahore', 'Karachi', 'Islamabad', 'Faisalabad', 'Rawalpindi'] },
  { value: 'USA', label: 'United States', cities: ['Chicago, IL', 'New York, NY', 'Austin, TX', 'Houston, TX', 'Los Angeles, CA'] },
  { value: 'UK', label: 'United Kingdom', cities: ['London', 'Manchester', 'Birmingham', 'Glasgow', 'Liverpool'] },
  { value: 'UAE', label: 'United Arab Emirates', cities: ['Dubai', 'Abu Dhabi', 'Sharjah'] },
  { value: 'Canada', label: 'Canada', cities: ['Toronto, ON', 'Vancouver, BC', 'Montreal, QC', 'Calgary, AB'] },
  { value: 'Australia', label: 'Australia', cities: ['Sydney', 'Melbourne', 'Brisbane', 'Perth'] },
];

const BrutalistDropdown = ({ label, icon: Icon, value, options, onChange, placeholder, disabled }) => {
  const [isOpen, setIsOpen] = useState(false);
  const selectedOption = options.find(o => o.value === value);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', position: 'relative', opacity: disabled ? 0.5 : 1, pointerEvents: disabled ? 'none' : 'auto' }}>
      <label style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold', textTransform: 'uppercase' }}>{label}</label>
      <div 
        onClick={() => setIsOpen(!isOpen)}
        style={{ 
          height: '44px', border: '2px solid var(--black)', backgroundColor: 'var(--white)', 
          display: 'flex', alignItems: 'center', padding: '0 12px', cursor: disabled ? 'not-allowed' : 'pointer',
          fontFamily: 'var(--font-body)', fontSize: '14px', justifyContent: 'space-between'
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          {Icon && <Icon size={18} color="var(--gray-mid)" />}
          {selectedOption ? <span>{selectedOption.icon && <span style={{ marginRight: '8px' }}>{selectedOption.icon}</span>}{selectedOption.label}</span> : <span style={{ color: 'var(--gray-mid)' }}>{placeholder}</span>}
        </div>
        <ChevronDown size={18} />
      </div>
      {isOpen && (
        <>
          <div style={{ position: 'fixed', inset: 0, zIndex: 9 }} onClick={() => setIsOpen(false)} />
          <div style={{ 
            position: 'absolute', top: '100%', left: 0, right: 0, zIndex: 10,
            backgroundColor: 'var(--white)', border: '2px solid var(--black)', borderTop: 'none',
            maxHeight: '250px', overflowY: 'auto'
          }}>
            {options.map(opt => (
              <div 
                key={opt.value}
                onClick={() => { onChange(opt.value); setIsOpen(false); }}
                onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--gray-light)'; }}
                onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}
                style={{
                  padding: '10px 12px', cursor: 'pointer', fontFamily: 'var(--font-body)', fontSize: '14px',
                  backgroundColor: value === opt.value ? 'var(--black)' : 'transparent',
                  color: value === opt.value ? 'var(--white)' : 'var(--black)',
                  display: 'flex', alignItems: 'center'
                }}
              >
                {opt.icon && <span style={{ marginRight: '8px' }}>{opt.icon}</span>}
                {opt.label}
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
};

const BrutalistAutocomplete = ({ label, icon: Icon, value, options, onChange, placeholder, disabled }) => {
  const [isOpen, setIsOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');

  const filteredOptions = options.filter(o => o.label.toLowerCase().includes(searchTerm.toLowerCase()));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', position: 'relative', opacity: disabled ? 0.5 : 1, pointerEvents: disabled ? 'none' : 'auto' }}>
      <label style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold', textTransform: 'uppercase' }}>{label}</label>
      <div style={{ 
          height: '44px', border: '2px solid var(--black)', backgroundColor: 'var(--white)', 
          display: 'flex', alignItems: 'center', padding: '0 12px', cursor: disabled ? 'not-allowed' : 'text',
          fontFamily: 'var(--font-body)', fontSize: '14px'
        }}
        onClick={() => !disabled && setIsOpen(true)}
      >
        {Icon && <Icon size={18} color="var(--gray-mid)" style={{ marginRight: '8px' }} />}
        <input 
          value={isOpen ? searchTerm : (options.find(o => o.value === value)?.label || value)}
          onChange={(e) => { setSearchTerm(e.target.value); setIsOpen(true); }}
          placeholder={placeholder}
          disabled={disabled}
          style={{ border: 'none', outline: 'none', width: '100%', fontFamily: 'inherit', fontSize: 'inherit', backgroundColor: 'transparent', cursor: disabled ? 'not-allowed' : 'text' }}
          onFocus={() => setIsOpen(true)}
        />
        <ChevronDown size={18} onClick={(e) => { e.stopPropagation(); if (!disabled) setIsOpen(!isOpen); }} style={{ cursor: disabled ? 'not-allowed' : 'pointer' }} />
      </div>
      {isOpen && (
        <>
          <div style={{ position: 'fixed', inset: 0, zIndex: 9 }} onClick={() => { setIsOpen(false); setSearchTerm(''); }} />
          <div style={{ 
            position: 'absolute', top: '100%', left: 0, right: 0, zIndex: 10,
            backgroundColor: 'var(--white)', border: '2px solid var(--black)', borderTop: 'none',
            maxHeight: '200px', overflowY: 'auto'
          }}>
            {filteredOptions.length > 0 ? filteredOptions.map(opt => (
              <div 
                key={opt.value}
                onClick={() => { onChange(opt.value); setIsOpen(false); setSearchTerm(''); }}
                onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--gray-light)'; }}
                onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}
                style={{
                  padding: '10px 12px', cursor: 'pointer', fontFamily: 'var(--font-body)', fontSize: '14px',
                  backgroundColor: value === opt.value ? 'var(--black)' : 'transparent',
                  color: value === opt.value ? 'var(--white)' : 'var(--black)'
                }}
              >
                {opt.label}
              </div>
            )) : (
              <div style={{ padding: '10px 12px', fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-mid)' }}>No cities found</div>
            )}
          </div>
        </>
      )}
    </div>
  );
};

const ProgressBar = ({ label, progress, isActive, isComplete }) => {
  let barColor = 'var(--gray-light)';
  if (isComplete) barColor = 'var(--green)';
  else if (isActive) barColor = 'var(--red)';

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: '500', textTransform: 'uppercase' }}>
        <span>{label}</span>
        <span>{Math.floor(progress)}%</span>
      </div>
      <div style={{ width: '100%', height: '8px', backgroundColor: 'var(--gray-light)', border: 'var(--border)' }}>
        <div style={{ 
          width: `${progress}%`, 
          height: '100%', 
          backgroundColor: barColor,
          transition: 'width 0.3s ease-out, background-color 0.3s'
        }} />
      </div>
    </div>
  );
};

const DiscoverPage = () => {
  const navigate = useNavigate();
  
  const [nicheSelect, setNicheSelect] = useState('');
  const [nicheCustom, setNicheCustom] = useState('');
  const [countrySelect, setCountrySelect] = useState('');
  const [citySelect, setCitySelect] = useState('');
  const [cityCustom, setCityCustom] = useState('');

  const niche = nicheSelect === 'custom' ? nicheCustom : (NICHE_OPTIONS.find(o => o.value === nicheSelect)?.label || nicheSelect);
  const city = citySelect === 'custom' ? cityCustom : citySelect;
  
  const [jobId, setJobId] = useState(null);
  
  // Mock simulation state (for fallback)
  const [isLocalMock, setIsLocalMock] = useState(false);
  const [mockState, setMockState] = useState('idle'); // idle, scanning, complete
  const [mockProg1, setMockProg1] = useState(0);
  const [mockProg2, setMockProg2] = useState(0);
  const [mockProg3, setMockProg3] = useState(0);

  const startScan = useStartScan();
  const cancelScan = useCancelScan();
  const { data: scanData, error: scanError, isError: isScanError } = useScanProgress(jobId);

  // Handle local mock simulation
  useEffect(() => {
    let interval;
    if (isLocalMock && mockState === 'scanning') {
      interval = setInterval(() => {
        setMockProg1(p1 => {
          if (p1 < 100) return Math.min(p1 + 25, 100);
          setMockProg2(p2 => {
            if (p2 < 100) return Math.min(p2 + 20, 100);
            setMockProg3(p3 => {
              if (p3 < 100) return Math.min(p3 + 30, 100);
              clearInterval(interval);
              setMockState('complete');
              return 100;
            });
            return 100;
          });
          return 100;
        });
      }, 1500);
    }
    return () => clearInterval(interval);
  }, [isLocalMock, mockState]);

  const handleStartScan = async () => {
    if (!niche || !city) return;
    setIsLocalMock(false);
    setJobId(null);
    startScan.reset();
    try {
      const res = await startScan.mutateAsync({ niche, city, useMockData: false });
      setJobId(res.jobId);
    } catch (err) {
      handleStartMock();
    }
  };

  const handleStartMock = () => {
    let currentNiche = niche;
    let currentCity = city;
    let currentCountry = countrySelect;
    
    if (!currentNiche || !currentCity) {
      currentNiche = 'Restaurants';
      currentCountry = 'Pakistan';
      currentCity = 'Lahore';
      setNicheSelect('Restaurants');
      setCountrySelect('Pakistan');
      setCitySelect('Lahore');
    }

    setIsLocalMock(true);
    setJobId(null);
    setMockState('scanning');
    setMockProg1(0); setMockProg2(0); setMockProg3(0);
    startScan.reset();
  };

  const getMockRedirectUrl = () => {
    const searchNiche = niche || 'Restaurants';
    const searchCity = city || 'Lahore';
    const searchCountry = countrySelect || 'Pakistan';
    
    const exactMatch = MOCK_LEADS_DATA.leads.find(l => l.scanName === `${searchNiche} · ${searchCity}`);
    if (exactMatch) {
      return `/leads?scan_id=${exactMatch.scanName}`;
    }
    
    return `/leads?search=${searchCountry}`;
  };

  const handleCancel = async () => {
    if (isLocalMock) {
      setMockState('idle');
      setMockProg1(0); setMockProg2(0); setMockProg3(0);
      setIsLocalMock(false);
    } else if (jobId) {
      try {
        await cancelScan.mutateAsync(jobId);
        setJobId(null);
      } catch (err) {
        alert("Failed to cancel scan.");
      }
    }
  };

  const handleReset = () => {
    setJobId(null);
    setIsLocalMock(false);
    setMockState('idle');
    setMockProg1(0); setMockProg2(0); setMockProg3(0);
    setNicheSelect('');
    setNicheCustom('');
    setCountrySelect('');
    setCitySelect('');
    setCityCustom('');
    startScan.reset();
  };

  // Compute UI state based on real backend data or mock state
  let currentView = 'idle'; // idle, active, complete, failed, unreachable
  let p1 = 0, p2 = 0, p3 = 0;
  let s1Active = false, s2Active = false, s3Active = false;
  let s1Done = false, s2Done = false, s3Done = false;
  let label1 = "1 · GATHERING BUSINESSES";
  let label2 = "2 · ENRICHING PROFILES";
  let label3 = "3 · SCORING LEADS";
  let scanFound = 0;
  let scanMessage = "";

  if (startScan.isPending) {
    currentView = 'initializing';
  } else if (isLocalMock) {
    if (mockState === 'idle') currentView = 'idle';
    else if (mockState === 'scanning') {
      currentView = 'active';
      p1 = mockProg1; p2 = mockProg2; p3 = mockProg3;
      if (p1 < 100) s1Active = true;
      else if (p2 < 100) { s1Done = true; s2Active = true; }
      else if (p3 < 100) { s1Done = true; s2Done = true; s3Active = true; }
    }
    else if (mockState === 'complete') {
      currentView = 'complete';
      scanFound = 23;
    }
  } else if (jobId && scanData) {
    const s = scanData.status;
    scanFound = scanData.found || 0;
    scanMessage = scanData.message || "";
    
    if (s === 'gathering') {
      currentView = 'active';
      p1 = scanData.progress;
      s1Active = true;
      label1 = scanMessage || label1;
    } else if (s === 'enriching') {
      currentView = 'active';
      p1 = 100; s1Done = true;
      p2 = scanData.progress; s2Active = true;
      label2 = scanMessage || label2;
    } else if (s === 'scoring') {
      currentView = 'active';
      p1 = 100; s1Done = true;
      p2 = 100; s2Done = true;
      p3 = scanData.progress; s3Active = true;
      label3 = scanMessage || label3;
    } else if (s === 'complete') {
      currentView = 'complete';
      p1 = 100; s1Done = true;
      p2 = 100; s2Done = true;
      p3 = 100; s3Done = true;
    } else if (s === 'failed') {
      currentView = 'failed';
    } else if (s === 'cancelled') {
      currentView = 'idle'; // Reset on server cancellation confirm
    }
  }

  // Handle get progress error
  if (isScanError) {
    currentView = 'failed';
    scanMessage = "Failed to fetch scan progress.";
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '48px', maxWidth: '800px', margin: '0 auto', paddingTop: '48px' }}>
      <header style={{ textAlign: 'center' }}>
        <h1 style={{ 
          fontFamily: 'var(--font-heading)', fontSize: '48px', fontWeight: '800', 
          textTransform: 'uppercase', margin: 0, lineHeight: 1 
        }}>
          SCAN ANY CITY. DECODE EVERY LEAD.
        </h1>
      </header>

      {currentView === 'idle' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <BrutalistDropdown 
              label="TARGET NICHE" 
              icon={Search} 
              value={nicheSelect} 
              options={NICHE_OPTIONS} 
              onChange={setNicheSelect} 
              placeholder="Select a niche..." 
            />
            {nicheSelect === 'custom' && (
              <Input 
                placeholder="Enter custom niche..." 
                value={nicheCustom} 
                onChange={(e) => setNicheCustom(e.target.value)} 
              />
            )}

            <div style={{ display: 'flex', gap: '16px' }}>
              <div style={{ flex: 1 }}>
                <BrutalistDropdown 
                  label="COUNTRY" 
                  icon={MapPin} 
                  value={countrySelect} 
                  options={COUNTRY_OPTIONS} 
                  onChange={(val) => { setCountrySelect(val); setCitySelect(''); }} 
                  placeholder="Select a country..." 
                />
              </div>
              <div style={{ flex: 1 }}>
                <BrutalistAutocomplete 
                  label="CITY" 
                  icon={MapPin} 
                  value={citySelect} 
                  options={
                    countrySelect 
                      ? [...(COUNTRY_OPTIONS.find(c => c.value === countrySelect)?.cities.map(c => ({ label: c, value: c })) || []), { label: 'Other...', value: 'custom' }] 
                      : []
                  } 
                  onChange={setCitySelect} 
                  placeholder={countrySelect ? "Search city..." : "Select country first"} 
                  disabled={!countrySelect}
                />
              </div>
            </div>
            {citySelect === 'custom' && (
              <Input 
                placeholder="Enter custom city..." 
                value={cityCustom} 
                onChange={(e) => setCityCustom(e.target.value)} 
              />
            )}
          </div>
          <div style={{ display: 'flex', gap: '16px', marginTop: '16px' }}>
            <Button 
              variant="primary" onClick={handleStartScan}
              style={{ flex: 1, height: '56px', fontSize: '14px' }}
            >
              START SCAN &rarr;
            </Button>
            <Button 
              variant="outline" onClick={handleStartMock}
              style={{ flex: 1, height: '56px', fontSize: '14px' }}
            >
              USE MOCK DATA
            </Button>
          </div>
        </div>
      )}

      {currentView === 'initializing' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', opacity: 0.5, pointerEvents: 'none' }}>
            <Input label="TARGET NICHE" icon={Search} value={niche} readOnly />
            <Input label="TARGET CITY" icon={MapPin} value={city} readOnly />
          </div>
          <div style={{ display: 'flex', gap: '16px', marginTop: '16px' }}>
            <Button variant="primary" style={{ flex: 1, height: '56px', fontSize: '14px', opacity: 0.7 }} disabled>
              INITIALIZING...
            </Button>
          </div>
        </div>
      )}

      {currentView === 'active' && (
        <div aria-live="polite" style={{ 
          backgroundColor: 'var(--white)', border: 'var(--border)', padding: '32px',
          display: 'flex', flexDirection: 'column', gap: '32px'
        }}>
          <ProgressBar label={label1} progress={p1} isActive={s1Active} isComplete={s1Done} />
          <ProgressBar label={label2} progress={p2} isActive={s2Active} isComplete={s2Done} />
          <ProgressBar label={label3} progress={p3} isActive={s3Active} isComplete={s3Done} />

          <button 
            onClick={handleCancel}
            disabled={cancelScan.isPending}
            style={{
              background: 'none', border: 'none', color: 'var(--red)',
              fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: '500',
              textTransform: 'uppercase', cursor: cancelScan.isPending ? 'wait' : 'pointer',
              alignSelf: 'center', marginTop: '16px'
            }}
          >
            {cancelScan.isPending ? '[CANCELLING...]' : '[CANCEL SCAN]'}
          </button>
        </div>
      )}

      {currentView === 'complete' && (
        <div style={{ 
          backgroundColor: 'var(--white)', border: 'var(--border)', padding: '48px 32px',
          display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '24px', textAlign: 'center'
        }}>
          <CheckCircle2 size={64} color="var(--green)" />
          <div>
            <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', margin: '0 0 8px 0' }}>✓ SCAN COMPLETE</h2>
            <p style={{ fontFamily: 'var(--font-body)', fontSize: '16px', color: 'var(--gray-dark)' }}>
              Found {scanFound} businesses &middot; <strong style={{ color: 'var(--black)' }}>{Math.floor(scanFound * 0.3)} high-priority leads</strong>
            </p>
          </div>
          <div style={{ display: 'flex', gap: '16px', marginTop: '8px' }}>
            <Button variant="primary" onClick={() => navigate(isLocalMock ? getMockRedirectUrl() : `/leads${jobId ? `?scan_id=${jobId}` : ''}`)}>
              VIEW LEADS &rarr;
            </Button>
            <Button variant="outline" onClick={handleReset}>
              RUN ANOTHER SCAN
            </Button>
          </div>
        </div>
      )}

      {currentView === 'failed' && (
        <div style={{ 
          backgroundColor: 'var(--white)', border: '2px solid var(--red)', padding: '48px 32px',
          display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '24px', textAlign: 'center'
        }}>
          <AlertTriangle size={64} color="var(--red)" />
          <div>
            <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', margin: '0 0 8px 0', color: 'var(--red)' }}>SCAN FAILED</h2>
            <p style={{ fontFamily: 'var(--font-body)', fontSize: '16px', color: 'var(--gray-dark)' }}>
              {scanMessage || "An unknown error occurred during the scan."}
            </p>
          </div>
          <Button variant="outline" onClick={handleStartScan}>
            RETRY
          </Button>
        </div>
      )}

      {currentView === 'unreachable' && (
        <div style={{ 
          backgroundColor: 'var(--white)', border: '2px solid var(--red)', padding: '48px 32px',
          display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '24px', textAlign: 'center'
        }}>
          <AlertTriangle size={64} color="var(--red)" />
          <div>
            <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', margin: '0 0 8px 0', color: 'var(--red)' }}>SCAN SERVICE UNAVAILABLE</h2>
            <p style={{ fontFamily: 'var(--font-body)', fontSize: '16px', color: 'var(--gray-dark)' }}>
              The backend service could not be reached.
            </p>
          </div>
          <Button variant="primary" onClick={handleStartMock}>
            USE MOCK DATA
          </Button>
        </div>
      )}

    </div>
  );
};

export default DiscoverPage;
