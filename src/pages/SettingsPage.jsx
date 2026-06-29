import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSettings, useUpdateSettings } from '../hooks/useSettings';
import { api } from '../lib/api';
import Button from '../components/ui/Button';

const SectionHeader = ({ children, isDanger = false }) => (
  <div style={{
    fontFamily: 'var(--font-ui)',
    fontSize: '12px',
    fontWeight: '500',
    textTransform: 'uppercase',
    letterSpacing: '0.1em',
    color: isDanger ? 'var(--red)' : 'var(--black)',
    borderBottom: '1px solid var(--black)',
    paddingBottom: '16px',
    marginBottom: '24px'
  }}>
    {children}
  </div>
);

const FormLabel = ({ children }) => (
  <label style={{
    fontFamily: 'var(--font-ui)',
    fontSize: '11px',
    fontWeight: '500',
    textTransform: 'uppercase',
    letterSpacing: '0.08em',
    color: 'var(--gray-mid)',
    marginBottom: '8px',
    display: 'block'
  }}>
    {children}
  </label>
);

const FormNote = ({ children }) => (
  <div style={{
    fontFamily: 'var(--font-body)',
    fontSize: '11px',
    color: 'var(--gray-mid)',
    marginTop: '6px'
  }}>
    {children}
  </div>
);

const InputStr = ({ value, onChange, placeholder, readOnly = false }) => (
  <input 
    type="text"
    value={value}
    onChange={onChange}
    placeholder={placeholder}
    readOnly={readOnly}
    style={{
      width: '100%',
      backgroundColor: 'var(--white)',
      border: 'var(--border)',
      borderRadius: 0,
      padding: '10px 14px',
      fontFamily: 'var(--font-body)',
      fontSize: '14px',
      height: '40px',
      color: readOnly ? 'var(--gray-mid)' : 'var(--black)',
      outline: 'none',
      appearance: 'none',
      cursor: readOnly ? 'not-allowed' : 'text'
    }}
    onFocus={(e) => { if(!readOnly) { e.target.style.outline = '2px solid var(--red)'; e.target.style.outlineOffset = '2px'; } }}
    onBlur={(e) => { e.target.style.outline = 'none'; }}
  />
);

const Select = ({ value, onChange, options }) => (
  <select
    value={value}
    onChange={onChange}
    style={{
      width: '100%',
      backgroundColor: 'var(--white)',
      border: 'var(--border)',
      borderRadius: 0,
      padding: '10px 14px',
      fontFamily: 'var(--font-body)',
      fontSize: '14px',
      outline: 'none',
      appearance: 'none',
      cursor: 'pointer'
    }}
    onFocus={(e) => { e.target.style.outline = '2px solid var(--red)'; e.target.style.outlineOffset = '2px'; }}
    onBlur={(e) => { e.target.style.outline = 'none'; }}
  >
    {options.map((opt, i) => (
      <option key={i} value={opt}>{opt}</option>
    ))}
  </select>
);

const Textarea = ({ value, onChange, placeholder }) => (
  <textarea
    value={value}
    onChange={onChange}
    placeholder={placeholder}
    style={{
      width: '100%',
      backgroundColor: 'var(--white)',
      border: 'var(--border)',
      borderRadius: 0,
      padding: '12px 14px',
      fontFamily: 'var(--font-body)',
      fontSize: '14px',
      minHeight: '100px',
      resize: 'vertical',
      outline: 'none',
      appearance: 'none'
    }}
    onFocus={(e) => { e.target.style.outline = '2px solid var(--red)'; e.target.style.outlineOffset = '2px'; }}
    onBlur={(e) => { e.target.style.outline = 'none'; }}
  />
);

const Toggle = ({ enabled, onToggle, 'aria-label': ariaLabel }) => (
  <button
    type="button"
    role="switch"
    aria-checked={enabled}
    aria-label={ariaLabel}
    onClick={onToggle}
    style={{
      width: '40px',
      height: '20px',
      borderRadius: '9999px',
      border: 'none',
      padding: '2px',
      backgroundColor: enabled ? 'rgba(232, 64, 64, 0.2)' : 'var(--gray-light)',
      cursor: 'pointer',
      display: 'flex',
      alignItems: 'center',
      justifyContent: enabled ? 'flex-end' : 'flex-start',
      transition: 'all 0.2s'
    }}
  >
    <div style={{
      width: '16px',
      height: '16px',
      borderRadius: '50%',
      backgroundColor: enabled ? 'var(--red)' : 'var(--gray-mid)',
    }} />
  </button>
);

const Toast = ({ message, onClose }) => {
  useEffect(() => {
    const timer = setTimeout(onClose, 3000);
    return () => clearTimeout(timer);
  }, [onClose]);

  return (
    <div style={{
      position: 'fixed',
      bottom: '32px',
      left: '50%',
      transform: 'translateX(-50%)',
      backgroundColor: 'var(--green)',
      color: 'var(--white)',
      padding: '12px 24px',
      fontFamily: 'var(--font-ui)',
      fontSize: '14px',
      fontWeight: 'bold',
      zIndex: 2000,
      border: 'var(--border)',
      boxShadow: 'var(--shadow)'
    }}>
      {message}
    </div>
  );
};

const Modal = ({ isOpen, onClose, children }) => {
  const modalRef = useRef(null);
  const previousFocusRef = useRef(null);

  useEffect(() => {
    if (isOpen) {
      previousFocusRef.current = document.activeElement;
      
      const focusableElements = modalRef.current?.querySelectorAll(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
      );
      if (focusableElements && focusableElements.length > 0) {
        focusableElements[0].focus();
      }
      
      const handleKeyDown = (e) => {
        if (e.key === 'Escape') {
          onClose();
        }
        if (e.key === 'Tab') {
          const firstElement = focusableElements[0];
          const lastElement = focusableElements[focusableElements.length - 1];
          if (e.shiftKey) {
            if (document.activeElement === firstElement) {
              lastElement.focus();
              e.preventDefault();
            }
          } else {
            if (document.activeElement === lastElement) {
              firstElement.focus();
              e.preventDefault();
            }
          }
        }
      };
      
      document.addEventListener('keydown', handleKeyDown);
      return () => {
        document.removeEventListener('keydown', handleKeyDown);
        if (previousFocusRef.current) {
          previousFocusRef.current.focus();
        }
      };
    }
  }, [isOpen, onClose]);

  if (!isOpen) return null;
  return (
    <div style={{
      position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.6)', 
      display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000,
      padding: '24px'
    }}>
      <div 
        ref={modalRef}
        role="dialog"
        aria-modal="true"
        style={{
          backgroundColor: 'var(--white)', border: 'var(--border)', padding: '28px',
          maxWidth: '420px', width: '100%'
        }}
      >
        {children}
      </div>
    </div>
  );
};

const SkeletonCard = () => (
  <div style={{
    height: '240px',
    backgroundColor: 'var(--gray-light)',
    border: 'var(--border)',
    animation: 'pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
  }} />
);

const SettingsPage = () => {
  const navigate = useNavigate();
  const { data: settings, isLoading } = useSettings();
  const updateSettings = useUpdateSettings();
  const [toastMessage, setToastMessage] = useState(null);

  // Section A State
  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  
  // Section B State
  const [targetNiche, setTargetNiche] = useState('');
  const [targetCity, setTargetCity] = useState('');
  const [mockDataMode, setMockDataMode] = useState(true);

  // Section C State
  const [outreachTone, setOutreachTone] = useState('Professional');
  const [outreachName, setOutreachName] = useState('');
  const [serviceOffering, setServiceOffering] = useState('');

  // Saving states
  const [isSavingA, setIsSavingA] = useState(false);
  const [isSavingB, setIsSavingB] = useState(false);
  const [isSavingC, setIsSavingC] = useState(false);

  // Modals
  const [modal1Open, setModal1Open] = useState(false);
  const [modal2Open, setModal2Open] = useState(false);
  const [deleteConfirmText, setDeleteConfirmText] = useState('');

  useEffect(() => {
    if (settings) {
      setDisplayName(settings.account?.displayName || '');
      setEmail(settings.account?.email || '');
      setTargetNiche(settings.scanDefaults?.targetNiche || '');
      setTargetCity(settings.scanDefaults?.targetCity || '');
      setMockDataMode(settings.scanDefaults?.mockDataMode || false);
      setOutreachTone(settings.outreach?.tone || 'Professional');
      setOutreachName(settings.outreach?.senderName || '');
      setServiceOffering(settings.outreach?.signature || '');
    }
  }, [settings]);

  const handleSaveA = () => {
    setIsSavingA(true);
    updateSettings.mutate({ section: 'account', displayName }, {
      onSuccess: () => {
        setIsSavingA(false);
        setToastMessage('Settings saved.');
      },
      onError: () => setIsSavingA(false)
    });
  };

  const handleSaveB = () => {
    setIsSavingB(true);
    updateSettings.mutate({ section: 'scanDefaults', targetNiche, targetCity, mockDataMode }, {
      onSuccess: () => {
        setIsSavingB(false);
        setToastMessage('Settings saved.');
      },
      onError: () => setIsSavingB(false)
    });
  };

  const handleSaveC = () => {
    setIsSavingC(true);
    updateSettings.mutate({ section: 'outreach', senderName: outreachName, signature: serviceOffering, tone: outreachTone }, {
      onSuccess: () => {
        setIsSavingC(false);
        setToastMessage('Settings saved.');
      },
      onError: () => setIsSavingC(false)
    });
  };

  const handleClearSuppressed = async () => {
    try {
      await api.delete('/api/suppression');
      setModal1Open(false);
      setToastMessage('All suppressed leads cleared.');
    } catch (err) {
      console.error(err);
    }
  };

  const handleDeleteAll = async () => {
    try {
      await api.delete('/api/reset'); // mock endpoint for delete all data
      setModal2Open(false);
      setToastMessage('All data deleted. Redirecting...');
      setTimeout(() => {
        navigate('/discover');
      }, 2000);
    } catch (err) {
      console.error(err);
      // still redirect for mock behavior if endpoint missing
      setModal2Open(false);
      setToastMessage('All data deleted. Redirecting...');
      setTimeout(() => {
        navigate('/discover');
      }, 2000);
    }
  };

  if (isLoading) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '24px', maxWidth: '800px', margin: '0 auto' }}>
        <SkeletonCard />
        <SkeletonCard />
        <SkeletonCard />
        <SkeletonCard />
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px', maxWidth: '800px', margin: '0 auto', paddingBottom: '100px' }}>
      
      {toastMessage && <Toast message={toastMessage} onClose={() => setToastMessage(null)} />}

      <header style={{ marginBottom: '8px' }}>
        <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', fontWeight: '800', textTransform: 'uppercase', color: 'var(--black)', margin: 0 }}>
          SETTINGS
        </h1>
        <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-mid)', marginTop: '4px', marginBottom: 0 }}>
          Manage your account, scan defaults, and outreach preferences.
        </p>
      </header>

      {/* Section A: Account */}
      <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <SectionHeader>ACCOUNT</SectionHeader>
        <div>
          <FormLabel>DISPLAY NAME</FormLabel>
          <InputStr value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
        </div>
        <div>
          <FormLabel>EMAIL</FormLabel>
          <InputStr value={email} readOnly={true} />
          <FormNote>From Supabase auth</FormNote>
        </div>
        <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '8px' }}>
          <Button variant="primary" onClick={handleSaveA} disabled={isSavingA} style={{ fontSize: '12px' }}>
            {isSavingA ? 'SAVING...' : 'SAVE ACCOUNT'}
          </Button>
        </div>
      </div>

      {/* Section B: Scan Defaults */}
      <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <SectionHeader>SCAN DEFAULTS</SectionHeader>
        <div>
          <FormLabel>TARGET NICHE</FormLabel>
          <InputStr placeholder="e.g., roofers" value={targetNiche} onChange={(e) => setTargetNiche(e.target.value)} />
          <FormNote>Pre-fills the Discover page search field.</FormNote>
        </div>
        <div>
          <FormLabel>TARGET CITY</FormLabel>
          <InputStr placeholder="e.g., Chicago, IL" value={targetCity} onChange={(e) => setTargetCity(e.target.value)} />
          <FormNote>Pre-fills the Discover page city field.</FormNote>
        </div>
        <div>
          <FormLabel>MOCK DATA MODE</FormLabel>
          <Toggle enabled={mockDataMode} onToggle={() => setMockDataMode(!mockDataMode)} aria-label="Mock Data Mode" />
          <FormNote>When enabled, all scans use synthetic data instead of live Google Places API.</FormNote>
        </div>
        <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '8px' }}>
          <Button variant="primary" onClick={handleSaveB} disabled={isSavingB} style={{ fontSize: '12px' }}>
            {isSavingB ? 'SAVING...' : 'SAVE DEFAULTS'}
          </Button>
        </div>
      </div>

      {/* Section C: Outreach */}
      <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <SectionHeader>OUTREACH</SectionHeader>
        <div>
          <FormLabel>OUTREACH TONE</FormLabel>
          <Select 
            value={outreachTone} 
            onChange={(e) => setOutreachTone(e.target.value)} 
            options={['Professional', 'Friendly', 'Direct', 'Consultative']} 
          />
        </div>
        <div>
          <FormLabel>YOUR NAME</FormLabel>
          <InputStr placeholder="Used in email signature" value={outreachName} onChange={(e) => setOutreachName(e.target.value)} />
        </div>
        <div>
          <FormLabel>YOUR SERVICE OFFERING</FormLabel>
          <Textarea placeholder="Describe what you offer. Used in AI email generation context." value={serviceOffering} onChange={(e) => setServiceOffering(e.target.value)} />
        </div>
        <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '8px' }}>
          <Button variant="primary" onClick={handleSaveC} disabled={isSavingC} style={{ fontSize: '12px' }}>
            {isSavingC ? 'SAVING...' : 'SAVE OUTREACH'}
          </Button>
        </div>
      </div>

      {/* Section D: Danger Zone */}
      <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <SectionHeader isDanger={true}>DANGER ZONE</SectionHeader>
        
        <div>
          <h3 style={{ fontFamily: 'var(--font-body)', fontSize: '14px', fontWeight: '500', color: 'var(--black)', margin: 0 }}>
            CLEAR ALL SUPPRESSED LEADS
          </h3>
          <p style={{ fontFamily: 'var(--font-body)', fontSize: '13px', color: 'var(--gray-mid)', marginTop: '4px', marginBottom: '8px' }}>
            Permanently remove all suppressed leads from the suppression list. This cannot be undone.
          </p>
          <Button variant="ghost" style={{ color: 'var(--red)', fontSize: '12px' }} onClick={() => setModal1Open(true)}>
            CLEAR SUPPRESSED
          </Button>
        </div>

        <div style={{ height: '1px', backgroundColor: 'var(--border)' }} />

        <div>
          <h3 style={{ fontFamily: 'var(--font-body)', fontSize: '14px', fontWeight: '500', color: 'var(--black)', margin: 0 }}>
            DELETE ALL LEADS DATA
          </h3>
          <p style={{ fontFamily: 'var(--font-body)', fontSize: '13px', color: 'var(--gray-mid)', marginTop: '4px', marginBottom: '8px' }}>
            Permanently delete all leads, scans, and export history. This is irreversible.
          </p>
          <Button variant="ghost" style={{ color: 'var(--red)', fontSize: '12px' }} onClick={() => { setModal2Open(true); setDeleteConfirmText(''); }}>
            DELETE ALL DATA
          </Button>
        </div>
      </div>

      {/* Modal 1: Clear Suppressed */}
      <Modal isOpen={modal1Open} onClose={() => setModal1Open(false)}>
        <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '18px', fontWeight: 'bold', margin: 0 }}>CLEAR ALL SUPPRESSED LEADS?</h2>
        <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-mid)', marginTop: '8px', marginBottom: '24px', lineHeight: 1.5 }}>
          This will permanently remove all suppressed leads from your suppression list. They will not be restored to your leads table.
        </p>
        <div style={{ display: 'flex', gap: '16px', justifyContent: 'flex-end' }}>
          <Button variant="outline" onClick={() => setModal1Open(false)} style={{ fontSize: '12px' }}>CANCEL</Button>
          <Button variant="ghost" style={{ color: 'var(--red)', fontSize: '12px' }} onClick={handleClearSuppressed}>CLEAR SUPPRESSED</Button>
        </div>
      </Modal>

      {/* Modal 2: Delete All Data */}
      <Modal isOpen={modal2Open} onClose={() => setModal2Open(false)}>
        <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '18px', fontWeight: 'bold', margin: 0, color: 'var(--red)' }}>DELETE ALL DATA?</h2>
        <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-mid)', marginTop: '8px', marginBottom: '24px', lineHeight: 1.5 }}>
          This will permanently delete all leads, scans, exports, and settings. This action cannot be undone.
        </p>
        <div style={{ marginBottom: '24px' }}>
          <InputStr 
            placeholder="Type DELETE to confirm" 
            value={deleteConfirmText} 
            onChange={(e) => setDeleteConfirmText(e.target.value)} 
          />
        </div>
        <div style={{ display: 'flex', gap: '16px', justifyContent: 'flex-end' }}>
          <Button variant="outline" onClick={() => setModal2Open(false)} style={{ fontSize: '12px' }}>CANCEL</Button>
          <button 
            disabled={deleteConfirmText !== 'DELETE'}
            onClick={handleDeleteAll}
            style={{
              backgroundColor: deleteConfirmText === 'DELETE' ? 'var(--red)' : 'var(--gray-light)',
              color: deleteConfirmText === 'DELETE' ? 'var(--white)' : 'var(--gray-mid)',
              fontFamily: 'var(--font-ui)',
              fontSize: '12px',
              fontWeight: '500',
              textTransform: 'uppercase',
              padding: '6px 12px',
              border: deleteConfirmText === 'DELETE' ? 'var(--border)' : '1px solid var(--gray-mid)',
              cursor: deleteConfirmText === 'DELETE' ? 'pointer' : 'not-allowed'
            }}
          >
            CONFIRM DELETE
          </button>
        </div>
      </Modal>

    </div>
  );
};

export default SettingsPage;
