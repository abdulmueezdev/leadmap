import React, { useState, useEffect } from 'react';
import { Download, Check } from 'lucide-react';
import { useExports, useRequestExport, useDownloadExport } from '../hooks/useExports';
import Button from '../components/ui/Button';

const formatDate = (isoString) => {
  const date = new Date(isoString);
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
};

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

const CardHeader = ({ children }) => (
  <div style={{
    fontFamily: 'var(--font-ui)',
    fontSize: '12px',
    fontWeight: '500',
    textTransform: 'uppercase',
    letterSpacing: '0.1em',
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

const StatusBadge = ({ status }) => {
  const styles = {
    PENDING: { bg: 'rgba(245,176,0,0.12)', color: 'var(--gold)' },
    READY: { bg: 'rgba(34,197,94,0.12)', color: 'var(--green)' },
    FAILED: { bg: 'rgba(232,64,64,0.12)', color: 'var(--red)' }
  };
  const config = styles[status] || styles.PENDING;

  return (
    <div style={{
      backgroundColor: config.bg,
      color: config.color,
      fontFamily: 'var(--font-ui)',
      fontSize: '11px',
      fontWeight: '500',
      textTransform: 'uppercase',
      letterSpacing: '0.06em',
      padding: '4px 10px',
      display: 'inline-block'
    }}>
      {status}
    </div>
  );
};

const SkeletonRow = () => (
  <div style={{
    backgroundColor: 'var(--white)',
    border: 'var(--border)',
    padding: '16px 20px',
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: '16px'
  }}>
    <div style={{ width: '60%' }}>
      <div style={{ height: '20px', width: '30%', backgroundColor: 'var(--gray-light)', marginBottom: '8px', animation: 'pulse 2s infinite' }} />
      <div style={{ height: '14px', width: '50%', backgroundColor: 'var(--gray-light)', marginBottom: '4px', animation: 'pulse 2s infinite' }} />
      <div style={{ height: '14px', width: '20%', backgroundColor: 'var(--gray-light)', animation: 'pulse 2s infinite' }} />
    </div>
    <div style={{ height: '32px', width: '100px', backgroundColor: 'var(--gray-light)', animation: 'pulse 2s infinite' }} />
  </div>
);

const ExportsPage = () => {
  const { data, isLoading } = useExports();
  const requestExport = useRequestExport();
  const downloadExport = useDownloadExport();
  
  const exportsList = data?.exports || [];
  
  const [scoreFilter, setScoreFilter] = useState('All Scores');
  const [scanFilter, setScanFilter] = useState('All Scans');
  const [includeDrafts, setIncludeDrafts] = useState(true);
  const [toastMessage, setToastMessage] = useState(null);

  const handleRequest = () => {
    requestExport.mutate({ scoreFilter, scanFilter, includeDrafts }, {
      onSuccess: (res) => {
        setToastMessage(`Export job #${res.job_id || res.jobId} requested.`);
        setScoreFilter('All Scores');
        setScanFilter('All Scans');
        setIncludeDrafts(true);
      }
    });
  };

  const handleDownload = (id) => {
    setToastMessage(`Export #${id} downloading...`);
    downloadExport.mutate(id);
  };
  
  const handleRetry = (exp) => {
    requestExport.mutate({ scoreFilter: exp.filters, scanFilter: exp.scan || 'All Scans', includeDrafts: true }, {
      onSuccess: (res) => {
        setToastMessage(`Export job #${res.job_id || res.jobId} requested (Retry).`);
      }
    });
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '32px', maxWidth: '800px', margin: '0 auto', paddingBottom: '100px' }}>
      
      {toastMessage && <Toast message={toastMessage} onClose={() => setToastMessage(null)} />}

      <header>
        <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', fontWeight: '800', textTransform: 'uppercase', color: 'var(--black)', margin: 0 }}>
          EXPORTS
        </h1>
        <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-mid)', marginTop: '4px', marginBottom: 0 }}>
          Request and download lead exports.
        </p>
      </header>

      {/* Request Export Card */}
      <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '24px' }}>
        <CardHeader>REQUEST EXPORT</CardHeader>
        
        <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div>
            <FormLabel>SCORE FILTER</FormLabel>
            <Select 
              value={scoreFilter} 
              onChange={(e) => setScoreFilter(e.target.value)} 
              options={['All Scores', 'High Priority (≥75)', 'Medium (40–74)', 'Low (<40)']} 
            />
          </div>
          
          <div>
            <FormLabel>SCAN FILTER</FormLabel>
            <Select 
              value={scanFilter} 
              onChange={(e) => setScanFilter(e.target.value)} 
              options={['All Scans', 'Roofers · Chicago (Jun 28)', 'Plumbers · Austin (Jun 27)', 'Dentists · Houston (Jun 26)']} 
            />
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }} onClick={() => setIncludeDrafts(!includeDrafts)}>
            <div style={{
              width: '16px', height: '16px', border: 'var(--border)', backgroundColor: includeDrafts ? 'var(--red)' : 'var(--white)',
              display: 'flex', alignItems: 'center', justifyContent: 'center'
            }}>
              {includeDrafts && <Check size={12} color="var(--white)" strokeWidth={3} />}
            </div>
            <span style={{ fontFamily: 'var(--font-ui)', fontSize: '11px', fontWeight: '500', textTransform: 'uppercase' }}>
              INCLUDE AI DRAFTS
            </span>
          </div>

          <button 
            onClick={handleRequest}
            disabled={requestExport.isPending}
            style={{
              backgroundColor: 'var(--red)',
              color: 'var(--white)',
              fontFamily: 'var(--font-ui)',
              fontSize: '14px',
              fontWeight: '500',
              textTransform: 'uppercase',
              padding: '12px 24px',
              border: 'var(--border)',
              cursor: requestExport.isPending ? 'not-allowed' : 'pointer',
              marginTop: '8px',
              width: '100%',
              transition: 'all 0.2s'
            }}
            onMouseEnter={(e) => !requestExport.isPending && (e.target.style.filter = 'brightness(1.1)')}
            onMouseLeave={(e) => !requestExport.isPending && (e.target.style.filter = 'brightness(1)')}
          >
            {requestExport.isPending ? 'REQUESTING...' : 'REQUEST EXPORT'}
          </button>
        </div>
      </div>

      {/* Export History List */}
      <div>
        <CardHeader>EXPORT HISTORY</CardHeader>
        
        <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          {isLoading ? (
            <>
              <SkeletonRow />
              <SkeletonRow />
              <SkeletonRow />
            </>
          ) : exportsList.length === 0 ? (
            <div style={{ padding: '64px', textAlign: 'center', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '16px' }}>
              <Download size={48} color="var(--gray-mid)" />
              <div>
                <h3 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px', color: 'var(--gray-mid)', margin: 0 }}>NO EXPORTS YET</h3>
                <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-mid)', marginTop: '8px' }}>
                  Request your first export above to get started.
                </p>
              </div>
            </div>
          ) : (
            exportsList.map(exp => (
              <div key={exp.id} style={{
                backgroundColor: 'var(--white)',
                border: 'var(--border)',
                padding: '16px 20px',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: '16px'
              }}>
                <div>
                  <div style={{ fontFamily: 'var(--font-heading)', fontSize: '16px', fontWeight: 'bold', color: 'var(--black)' }}>
                    Export #{exp.id}
                  </div>
                  <div style={{ fontFamily: 'var(--font-body)', fontSize: '13px', color: 'var(--gray-mid)', margin: '4px 0' }}>
                    {exp.filter} {exp.scan !== 'All Scans' && `or ${exp.scan}`}
                  </div>
                  <div style={{ fontFamily: 'var(--font-body)', fontSize: '12px', color: 'var(--gray-mid)' }}>
                    {formatDate(exp.date)}
                  </div>
                </div>
                
                <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                  <StatusBadge status={exp.status} />
                  
                  {exp.status === 'READY' && (
                    <button 
                      onClick={() => handleDownload(exp.id)}
                      style={{
                        backgroundColor: 'var(--white)',
                        color: 'var(--black)',
                        border: 'var(--border)',
                        fontFamily: 'var(--font-ui)',
                        fontSize: '11px',
                        fontWeight: '500',
                        textTransform: 'uppercase',
                        padding: '6px 12px',
                        cursor: 'pointer'
                      }}
                    >
                      ↓ DOWNLOAD
                    </button>
                  )}
                  {exp.status === 'PENDING' && (
                    <span style={{ fontFamily: 'var(--font-body)', fontSize: '12px', color: 'var(--gray-mid)', padding: '6px 12px' }}>
                      Generating...
                    </span>
                  )}
                  {exp.status === 'FAILED' && (
                    <button 
                      onClick={() => handleRetry(exp)}
                      style={{
                        backgroundColor: 'transparent',
                        color: 'var(--red)',
                        border: 'none',
                        fontFamily: 'var(--font-ui)',
                        fontSize: '11px',
                        fontWeight: '500',
                        textTransform: 'uppercase',
                        padding: '6px 12px',
                        cursor: 'pointer'
                      }}
                    >
                      RETRY
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>

    </div>
  );
};

export default ExportsPage;
