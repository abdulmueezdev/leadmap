import React, { useState, useEffect } from 'react';
import { Download, Check } from 'lucide-react';
import { generateCSV, downloadCSV } from '../lib/csvExport';
import { activeLeads } from '../lib/leadState';
import { MOCK_EXPORTS_DATA } from '../lib/mockData';
import Button from '../components/ui/Button';
import EmptyState from '../components/ui/EmptyState';

const Toast = ({ message, type = 'success', onClose }) => {
  useEffect(() => {
    const timer = setTimeout(onClose, 3000);
    return () => clearTimeout(timer);
  }, [onClose]);

  const bgColors = {
    success: 'var(--green)',
    warning: 'var(--gold)',
    error: 'var(--red)'
  };

  return (
    <div style={{
      position: 'fixed',
      bottom: '32px',
      left: '50%',
      transform: 'translateX(-50%)',
      backgroundColor: bgColors[type] || bgColors.success,
      color: type === 'warning' ? 'var(--black)' : 'var(--white)',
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

export default function ExportsPage() {
  try {
  const [exports, setExports] = useState(MOCK_EXPORTS_DATA.exports || []);
  const [scoreFilter, setScoreFilter] = useState('all');
  const [scanFilter, setScanFilter] = useState('all');
  const [includeDrafts, setIncludeDrafts] = useState(false);
  const [toastMessage, setToastMessage] = useState(null);

  const toast = {
    success: (msg) => setToastMessage({ text: msg, type: 'success' }),
    warning: (msg) => setToastMessage({ text: msg, type: 'warning' }),
    error: (msg) => setToastMessage({ text: msg, type: 'error' })
  };

  const handleRequestExport = () => {
    // Filter leads
    let leadsToExport = [...activeLeads];
    
    if (scoreFilter === 'high') {
      leadsToExport = leadsToExport.filter(l => l.score >= 75);
    } else if (scoreFilter === 'medium') {
      leadsToExport = leadsToExport.filter(l => l.score >= 40 && l.score < 75);
    } else if (scoreFilter === 'low') {
      leadsToExport = leadsToExport.filter(l => l.score < 40 && l.score > 0);
    } else if (scoreFilter === 'none') {
      leadsToExport = leadsToExport.filter(l => l.score === 0);
    }

    if (scanFilter !== 'all') {
      leadsToExport = leadsToExport.filter(l => l.scanId === scanFilter);
    }

    // Generate CSV
    const csvContent = generateCSV(leadsToExport, includeDrafts);
    const timestamp = new Date().toISOString().slice(0, 10);
    const filename = `leadmap-export-${timestamp}.csv`;

    // Download immediately
    downloadCSV(csvContent, filename);

    // Add to history
    const newExport = {
      id: `export-${Date.now()}`,
      name: scoreFilter === 'all' ? 'All Leads' : `${scoreFilter.charAt(0).toUpperCase() + scoreFilter.slice(1)} Priority`,
      filter: scoreFilter === 'all' ? 'All · Score ≥ 0' : `Score ${scoreFilter}`,
      date: new Date().toISOString(),
      status: 'READY',
      recordCount: leadsToExport.length,
      csvContent // Store for re-download
    };

    setExports(prev => [newExport, ...prev]);
    
    toast.success(`Export ready — ${leadsToExport.length} leads downloaded`);
  };

  const handleDownload = (exportItem) => {
    if (exportItem.status !== 'READY') {
      toast.warning('Export is still being generated');
      return;
    }
    
    const filename = `leadmap-export-${exportItem.id.slice(-6)}.csv`;
    downloadCSV(exportItem.csvContent, filename);
    toast.success('Download started');
  };

  return (
    <div className="exports-page" style={{ paddingBottom: '100px' }}>
      {toastMessage && (
        <Toast 
          message={toastMessage.text} 
          type={toastMessage.type} 
          onClose={() => setToastMessage(null)} 
        />
      )}

      {/* Export Request Form */}
      <div className="export-form-card">
        <h2 className="page-title" style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', fontWeight: '800', textTransform: 'uppercase', margin: '0 0 24px 0' }}>EXPORT LEADS TO CSV</h2>
        
        <div className="form-group">
          <label className="form-label">SCORE FILTER</label>
          <select 
            className="form-select" 
            value={scoreFilter} 
            onChange={e => setScoreFilter(e.target.value)}
          >
            <option value="all">All Leads</option>
            <option value="high">High Priority (≥75)</option>
            <option value="medium">Medium (40-74)</option>
            <option value="low">Low (&lt;40)</option>
            <option value="none">No Signals (0)</option>
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">SCAN</label>
          <select 
            className="form-select" 
            value={scanFilter} 
            onChange={e => setScanFilter(e.target.value)}
          >
            <option value="all">All Scans</option>
            {/* Populate from unique scanIds in activeLeads */}
            {[...new Set(activeLeads.map(l => l.scanId))].map(scanId => (
              <option key={scanId} value={scanId}>
                {activeLeads.find(l => l.scanId === scanId)?.scanName || scanId}
              </option>
            ))}
          </select>
        </div>

        <label className="form-checkbox">
          <input 
            type="checkbox" 
            checked={includeDrafts}
            onChange={e => setIncludeDrafts(e.target.checked)}
          />
          <span>INCLUDE AI EMAIL DRAFTS</span>
        </label>

        <Button variant="primary" onClick={handleRequestExport}>
          REQUEST EXPORT
        </Button>
      </div>

      {/* Export History */}
      <div className="export-history" style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '24px' }}>
        <h3 className="section-title" style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: '500', textTransform: 'uppercase', letterSpacing: '0.1em', borderBottom: '1px solid var(--black)', paddingBottom: '16px', marginBottom: '24px' }}>EXPORT HISTORY</h3>
        
        <table className="data-table" style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontFamily: 'var(--font-body)' }}>
          <thead>
            <tr style={{ borderBottom: '2px solid var(--black)' }}>
              <th style={{ padding: '12px', fontFamily: 'var(--font-ui)', fontSize: '11px', color: 'var(--gray-mid)', textTransform: 'uppercase' }}>EXPORT</th>
              <th style={{ padding: '12px', fontFamily: 'var(--font-ui)', fontSize: '11px', color: 'var(--gray-mid)', textTransform: 'uppercase' }}>FILTER</th>
              <th style={{ padding: '12px', fontFamily: 'var(--font-ui)', fontSize: '11px', color: 'var(--gray-mid)', textTransform: 'uppercase' }}>DATE</th>
              <th style={{ padding: '12px', fontFamily: 'var(--font-ui)', fontSize: '11px', color: 'var(--gray-mid)', textTransform: 'uppercase' }}>STATUS</th>
              <th style={{ padding: '12px', fontFamily: 'var(--font-ui)', fontSize: '11px', color: 'var(--gray-mid)', textTransform: 'uppercase' }}>RECORDS</th>
              <th style={{ padding: '12px', fontFamily: 'var(--font-ui)', fontSize: '11px', color: 'var(--gray-mid)', textTransform: 'uppercase' }}>ACTION</th>
            </tr>
          </thead>
          <tbody>
          {exports.length === 0 ? (
            <tr>
              <td colSpan="6" style={{ padding: 0 }}>
                <EmptyState 
                  title="NO EXPORTS YET"
                  message="Run a filter and request your first export above."
                />
              </td>
            </tr>
          ) : (
            exports.map(item => (
              <tr key={item.id} style={{ borderBottom: '1px solid var(--gray-light)' }}>
                <td style={{ padding: '12px', fontWeight: 'bold' }}>{item.name || `Export #${item.id.slice(-6)}`}</td>
                <td style={{ padding: '12px', fontSize: '13px', color: 'var(--gray-mid)' }}>{item.filter}</td>
                <td style={{ padding: '12px', fontSize: '12px', color: 'var(--gray-mid)' }}>{new Date(item.date).toLocaleDateString()}</td>
                <td style={{ padding: '12px' }}><StatusBadge status={item.status} /></td>
                <td style={{ padding: '12px' }}>{item.recordCount || item.records}</td>
                <td style={{ padding: '12px' }}>
                  {item.status === 'READY' ? (
                    <Button variant="outline" size="sm" onClick={() => handleDownload(item)}>
                      ↓ DOWNLOAD
                    </Button>
                  ) : (
                    <span className="pending-text">GENERATING...</span>
                  )}
                </td>
              </tr>
            ))
          )}
          </tbody>
        </table>
      </div>
    </div>
  );
  } catch (error) {
    console.error('ExportsPage crash:', error);
    return (
      <div className="error-fallback" style={{ padding: '64px', textAlign: 'center', fontFamily: 'var(--font-body)' }}>
        <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', color: 'var(--red)', textTransform: 'uppercase' }}>EXPORTS TEMPORARILY UNAVAILABLE</h2>
        <p style={{ margin: '16px 0', color: 'var(--gray-dark)' }}>Error: {error.message}</p>
        <button onClick={() => window.location.reload()} style={{ padding: '12px 24px', backgroundColor: 'var(--black)', color: 'var(--white)', border: 'none', cursor: 'pointer', fontWeight: 'bold' }}>RELOAD PAGE</button>
      </div>
    );
  }
}
