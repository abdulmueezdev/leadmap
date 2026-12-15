import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Search, MapPin, CheckCircle2, AlertTriangle, ChevronDown } from 'lucide-react';
import Input from '../components/ui/Input';
import Button from '../components/ui/Button';
import { useStartScan, useScanProgress, useCancelScan } from '../hooks/useScan';
import { useSettings } from '../hooks/useSettings';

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
  { value: 'Other', label: 'Other', cities: [] },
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

const ERROR_MESSAGES = {
  provider_storage_not_approved: 'Live scanning is paused until Google Places storage and export rules are reviewed.',
  provider_not_configured: 'No Google Places API key is configured for this account or server.',
  credential_decryption_failed: 'The saved Google Places credential could not be decrypted. Update it in Settings.',
  provider_credentials_invalid: 'Google Places rejected the configured credential.',
  provider_access_denied: 'Google Places denied this request. Check API restrictions, enablement and billing.',
  provider_request_rejected: 'Google Places rejected the search request.',
  provider_rate_limited: 'Google Places rate limited the scan. Try again later.',
  provider_timeout: 'Google Places did not respond before the request timed out.',
  provider_network_error: 'The scan worker could not reach Google Places.',
  provider_unavailable: 'Google Places is temporarily unavailable.',
  worker_queue_unavailable: 'The scan could not be queued because the worker service is unavailable.',
  worker_failed: 'The scan worker stopped unexpectedly. The failure was recorded.',
};

const DiscoverPage = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const urlScanId = searchParams.get('scan_id');
  const [nicheSelect, setNicheSelect] = useState('');
  const [nicheCustom, setNicheCustom] = useState('');
  const [countrySelect, setCountrySelect] = useState('');
  const [citySelect, setCitySelect] = useState('');
  const [cityCustom, setCityCustom] = useState('');
  const [scanId, setScanId] = useState(urlScanId);
  const { data: userSettings } = useSettings();
  const niche = nicheSelect === 'custom' ? nicheCustom : (NICHE_OPTIONS.find(o => o.value === nicheSelect)?.label || nicheSelect);
  const city = citySelect === 'custom' ? cityCustom : citySelect;

  useEffect(() => setScanId(urlScanId), [urlScanId]);
  useEffect(() => {
    const defaultNiche = userSettings?.scanDefaults?.targetNiche;
    if (defaultNiche && !nicheSelect) {
      const option = NICHE_OPTIONS.find((item) => item.value.toLowerCase() === defaultNiche.toLowerCase() || item.label.toLowerCase() === defaultNiche.toLowerCase());
      if (option) setNicheSelect(option.value);
      else { setNicheSelect('custom'); setNicheCustom(defaultNiche); }
    }
    const defaultCity = userSettings?.scanDefaults?.targetCity;
    if (defaultCity && !citySelect) {
      const country = COUNTRY_OPTIONS.find((item) => item.cities.some((cityName) => cityName.toLowerCase() === defaultCity.toLowerCase()));
      if (country) {
        setCountrySelect(country.value);
        setCitySelect(country.cities.find((cityName) => cityName.toLowerCase() === defaultCity.toLowerCase()));
      } else {
        setCountrySelect('Other');
        setCitySelect('custom');
        setCityCustom(defaultCity);
      }
    }
  }, [userSettings, nicheSelect, citySelect]);
  const startScan = useStartScan();
  const cancelScan = useCancelScan();
  const { data: scanData, error: scanError, isError: isScanError } = useScanProgress(scanId);

  const handleStartScan = async (useMockData = false) => {
    if (!niche.trim() || !city.trim()) return;
    setScanId(null);
    startScan.reset();
    try {
      const scan = await startScan.mutateAsync({ niche: niche.trim(), city: city.trim(), useMockData, maxResults: Number(userSettings?.scanDefaults?.defaultLimit) || 20 });
      setScanId(scan.id);
      setSearchParams({ scan_id: scan.id }, { replace: true });
    } catch {
      // The failed mutation is rendered as a real service error below.
    }
  };

  const handleCancel = async () => {
    if (!scanId) return;
    try {
      await cancelScan.mutateAsync(scanId);
    } catch {
      // Keep polling the persisted scan; the error remains visible to the user.
    }
  };

  const handleReset = () => {
    setScanId(null);
    setSearchParams({}, { replace: true });
    setNicheSelect('');
    setNicheCustom('');
    setCountrySelect('');
    setCitySelect('');
    setCityCustom('');
    startScan.reset();
  };

  let currentView = 'idle';
  let p1 = 0, p2 = 0, p3 = 0;
  let s1Active = false, s2Active = false, s3Active = false;
  let s1Done = false, s2Done = false, s3Done = false;
  let label1 = '1 · GATHERING BUSINESSES';
  let label2 = '2 · ENRICHING PROFILES';
  let label3 = '3 · SCORING LEADS';
  let scanFound = 0;
  let scanScored = 0;
  let scanMessage = '';

  if (startScan.isPending) {
    currentView = 'initializing';
  } else if (scanId && scanData) {
    const total = scanData.total_places || 0;
    const maximum = Math.max(scanData.max_results || 1, 1);
    scanFound = total;
    scanScored = scanData.scored_count || 0;
    scanMessage = scanData.error_code ? (ERROR_MESSAGES[scanData.error_code] || 'The scan failed. Check the service configuration and retry.') : '';
    if (scanData.status === 'pending' || scanData.status === 'gathering') {
      currentView = 'active';
      p1 = Math.min(100, total ? (total / maximum) * 100 : 0);
      s1Active = true;
      label1 = scanData.status === 'pending' ? '1 · WAITING FOR SCAN WORKER' : label1;
    } else if (scanData.status === 'enriching') {
      currentView = 'active';
      p1 = 100; s1Done = true;
      p2 = total ? Math.min(100, (scanData.enriched_count / total) * 100) : 100;
      s2Active = true;
    } else if (scanData.status === 'scoring') {
      currentView = 'active';
      p1 = 100; p2 = 100; s1Done = true; s2Done = true; s3Active = true;
      p3 = total ? Math.min(100, (scanScored / total) * 100) : 0;
    } else if (scanData.status === 'completed') {
      currentView = 'complete';
      p1 = 100; p2 = 100; p3 = 100; s1Done = true; s2Done = true; s3Done = true;
    } else if (scanData.status === 'failed') {
      currentView = 'failed';
    } else if (scanData.status === 'cancelled') {
      currentView = 'cancelled';
    }
    if (scanData.cancel_requested && currentView === 'active') scanMessage = 'Cancellation requested. The worker will stop at its next safe checkpoint.';
  } else if (isScanError || startScan.isError) {
    currentView = 'failed';
    const code = startScan.error?.response?.data?.detail || scanData?.error_code || scanError?.response?.data?.detail;
    scanMessage = ERROR_MESSAGES[code] || (isScanError ? 'Could not load this scan. Check your connection and retry.' : 'The scan could not be started. Check the service configuration and retry.');
  } else if (scanId) {
    currentView = 'initializing';
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '48px', maxWidth: '800px', margin: '0 auto', paddingTop: '48px' }}>
      <header style={{ textAlign: 'center' }}>
        <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '48px', fontWeight: '800', textTransform: 'uppercase', margin: 0, lineHeight: 1 }}>
          SCAN ANY CITY. DECODE EVERY LEAD.
        </h1>
      </header>

      {currentView === 'idle' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <BrutalistDropdown label="TARGET NICHE" icon={Search} value={nicheSelect} options={NICHE_OPTIONS} onChange={setNicheSelect} placeholder="Select a niche..." />
            {nicheSelect === 'custom' && <Input placeholder="Enter custom niche..." value={nicheCustom} onChange={(e) => setNicheCustom(e.target.value)} />}
            <div style={{ display: 'flex', gap: '16px' }}>
              <div style={{ flex: 1 }}>
                <BrutalistDropdown label="COUNTRY" icon={MapPin} value={countrySelect} options={COUNTRY_OPTIONS} onChange={(val) => { setCountrySelect(val); setCitySelect(''); }} placeholder="Select a country..." />
              </div>
              <div style={{ flex: 1 }}>
                <BrutalistAutocomplete label="CITY" icon={MapPin} value={citySelect} options={countrySelect ? [...(COUNTRY_OPTIONS.find(c => c.value === countrySelect)?.cities.map(c => ({ label: c, value: c })) || []), { label: 'Other...', value: 'custom' }] : []} onChange={setCitySelect} placeholder={countrySelect ? 'Search city...' : 'Select country first'} disabled={!countrySelect} />
              </div>
            </div>
            {citySelect === 'custom' && <Input placeholder="Enter custom city..." value={cityCustom} onChange={(e) => setCityCustom(e.target.value)} />}
          </div>
          <div style={{ display: 'flex', gap: '16px', marginTop: '16px' }}>
            <Button variant="primary" onClick={() => handleStartScan(false)} disabled={!niche.trim() || !city.trim()} style={{ flex: 1, height: '56px', fontSize: '14px' }}>
              START LIVE SCAN →
            </Button>
            <Button variant="outline" onClick={() => handleStartScan(true)} disabled={!niche.trim() || !city.trim()} style={{ flex: 1, height: '56px', fontSize: '14px' }}>
              RUN FIXTURE SCAN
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
          <Button variant="primary" style={{ height: '56px', opacity: 0.7 }} disabled>LOADING PERSISTED SCAN...</Button>
        </div>
      )}

      {currentView === 'active' && (
        <div aria-live="polite" style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '32px', display: 'flex', flexDirection: 'column', gap: '32px' }}>
          {scanData?.mode === 'fixture' && <strong style={{ color: 'var(--red)', textAlign: 'center' }}>DETERMINISTIC FIXTURE DATA · NOT LIVE BUSINESS DATA</strong>}
          {scanMessage && <p role="status" style={{ textAlign: 'center', color: 'var(--gray-dark)' }}>{scanMessage}</p>}
          <ProgressBar label={label1} progress={p1} isActive={s1Active} isComplete={s1Done} />
          <ProgressBar label={label2} progress={p2} isActive={s2Active} isComplete={s2Done} />
          <ProgressBar label={label3} progress={p3} isActive={s3Active} isComplete={s3Done} />
          <p style={{ textAlign: 'center', fontFamily: 'var(--font-body)' }}>
            {scanFound} discovered · {scanData?.enriched_count || 0} enriched · {scanScored} scored
          </p>
          <button onClick={handleCancel} disabled={cancelScan.isPending || scanData?.cancel_requested} style={{ background: 'none', border: 'none', color: 'var(--red)', fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: '500', textTransform: 'uppercase', cursor: 'pointer', alignSelf: 'center', marginTop: '16px' }}>
            {scanData?.cancel_requested || cancelScan.isPending ? '[CANCELLING...]' : '[CANCEL SCAN]'}
          </button>
        </div>
      )}

      {currentView === 'complete' && (
        <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '48px 32px', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '24px', textAlign: 'center' }}>
          <CheckCircle2 size={64} color="var(--green)" />
          {scanData?.mode === 'fixture' && <strong style={{ color: 'var(--red)' }}>FIXTURE SCAN · RESULTS ARE SYNTHETIC</strong>}
          <div>
            <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', margin: '0 0 8px 0' }}>✓ SCAN COMPLETE</h2>
            <p style={{ fontFamily: 'var(--font-body)', fontSize: '16px', color: 'var(--gray-dark)' }}>
              Found {scanFound} businesses · scored {scanScored} leads
            </p>
          </div>
          <div style={{ display: 'flex', gap: '16px', marginTop: '8px' }}>
            <Button variant="primary" onClick={() => navigate(`/leads?scan_id=${scanId}`)}>VIEW LEADS →</Button>
            <Button variant="outline" onClick={handleReset}>RUN ANOTHER SCAN</Button>
          </div>
        </div>
      )}

      {currentView === 'failed' && (
        <div style={{ backgroundColor: 'var(--white)', border: '2px solid var(--red)', padding: '48px 32px', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '24px', textAlign: 'center' }}>
          <AlertTriangle size={64} color="var(--red)" />
          <div>
            <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', margin: '0 0 8px 0', color: 'var(--red)' }}>SCAN FAILED</h2>
            <p role="alert" style={{ fontFamily: 'var(--font-body)', fontSize: '16px', color: 'var(--gray-dark)' }}>{scanMessage || 'The scan failed. Review service configuration and retry.'}</p>
          </div>
          <div style={{ display: 'flex', gap: '16px' }}>
            <Button variant="outline" onClick={() => handleStartScan(false)}>RETRY LIVE SCAN</Button>
            <Button variant="ghost" onClick={handleReset}>BACK</Button>
          </div>
        </div>
      )}

      {currentView === 'cancelled' && (
        <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '48px 32px', textAlign: 'center' }}>
          <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px' }}>SCAN CANCELLED</h2>
          <p>{scanFound} businesses were persisted before cancellation.</p>
          <Button variant="outline" onClick={handleReset}>START ANOTHER SCAN</Button>
        </div>
      )}
    </div>
  );
};

export default DiscoverPage;
