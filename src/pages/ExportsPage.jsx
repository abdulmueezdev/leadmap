import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../lib/api';
import { useDownloadExport, useExports, useRequestExport } from '../hooks/useExports';
import Button from '../components/ui/Button';
import EmptyState from '../components/ui/EmptyState';

const StatusBadge = ({ status }) => {
  const label = status === 'completed' ? 'READY' : status.toUpperCase();
  const color = status === 'completed' ? 'var(--green)' : status === 'failed' ? 'var(--red)' : 'var(--gold)';
  return <span style={{ color, fontFamily: 'var(--font-ui)', fontSize: '11px', fontWeight: 'bold' }}>{label}</span>;
};

export default function ExportsPage() {
  const [scoreFilter, setScoreFilter] = useState('all');
  const [scanFilter, setScanFilter] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const exportsQuery = useExports();
  const scansQuery = useQuery({
    queryKey: ['scans'],
    queryFn: async () => (await api.get('/v1/scans?limit=100')).data.data || [],
    staleTime: 30 * 1000,
    retry: 0,
  });
  const requestExport = useRequestExport();
  const downloadExport = useDownloadExport();
  const exports = exportsQuery.data || [];
  const scans = scansQuery.data || [];

  const handleRequestExport = () => {
    setErrorMessage('');
    const filters = {};
    if (scanFilter) filters.scan_id = scanFilter;
    if (scoreFilter === 'high') filters.score_min = 75;
    if (scoreFilter === 'medium') { filters.score_min = 40; filters.score_max = 74; }
    if (scoreFilter === 'low') filters.score_max = 39;
    requestExport.mutate(filters, {
      onError: (error) => setErrorMessage(error.response?.data?.detail || 'Export could not be created.'),
    });
  };

  return (
    <div className="exports-page" style={{ display: 'flex', flexDirection: 'column', gap: '24px', paddingBottom: '100px' }}>
      <section className="export-form-card" style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '24px', display: 'grid', gap: '16px' }}>
        <h1 className="page-title" style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', fontWeight: '800', textTransform: 'uppercase', margin: 0 }}>EXPORT LEADS WITH NOTICES</h1>
        <label className="form-group" style={{ display: 'grid', gap: '8px' }}>
          <span className="form-label">SCORE FILTER</span>
          <select className="form-select" value={scoreFilter} onChange={(event) => setScoreFilter(event.target.value)}>
            <option value="all">All Leads</option>
            <option value="high">High Priority (75+)</option>
            <option value="medium">Medium (40–74)</option>
            <option value="low">Low (0–39)</option>
          </select>
        </label>
        <label className="form-group" style={{ display: 'grid', gap: '8px' }}>
          <span className="form-label">SCAN</span>
          <select className="form-select" value={scanFilter} onChange={(event) => setScanFilter(event.target.value)}>
            <option value="">All Scans</option>
            {scans.map((scan) => <option key={scan.id} value={scan.id}>{scan.query} · {scan.city}</option>)}
          </select>
        </label>
        <p style={{ color: 'var(--gray-mid)', margin: 0 }}>Downloads are ZIP files containing businesses.csv and any required provider license text. Outreach drafts are not included.</p>
        {errorMessage && <p role="alert" style={{ color: 'var(--red)', margin: 0 }}>{errorMessage}</p>}
        <Button variant="primary" onClick={handleRequestExport} disabled={requestExport.isPending || scansQuery.isError}>
          {requestExport.isPending ? 'REQUESTING…' : 'REQUEST EXPORT'}
        </Button>
      </section>

      <section className="export-history" style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '24px' }}>
        <h2 style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold', textTransform: 'uppercase', borderBottom: '1px solid var(--black)', paddingBottom: '16px', marginBottom: '24px' }}>EXPORT HISTORY</h2>
        {exportsQuery.isError ? (
          <p role="alert" style={{ color: 'var(--red)' }}>Export history is unavailable. Retry the request.</p>
        ) : exports.length === 0 ? (
          <EmptyState title="NO EXPORTS YET" message="Completed exports will appear here." />
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontFamily: 'var(--font-body)' }}>
              <thead><tr><th>DATE</th><th>STATUS</th><th>RECORDS</th><th>ACTION</th></tr></thead>
              <tbody>{exports.map((item) => (
                <tr key={item.id} style={{ borderBottom: '1px solid var(--gray-light)' }}>
                  <td style={{ padding: '12px' }}>{item.created_at ? new Date(item.created_at).toLocaleString() : '—'}</td>
                  <td style={{ padding: '12px' }}><StatusBadge status={item.status} /></td>
                  <td style={{ padding: '12px' }}>{item.record_count ?? '—'}</td>
                  <td style={{ padding: '12px' }}>
                    {item.status === 'completed' && <Button variant="outline" size="sm" onClick={() => downloadExport.mutate(item.id)}>DOWNLOAD ZIP</Button>}
                    {item.status === 'failed' && <span style={{ color: 'var(--red)' }}>Not generated</span>}
                  </td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
