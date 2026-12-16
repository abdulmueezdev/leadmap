import React, { useEffect, useState } from 'react';
import { api } from '../lib/api';
import Button from './ui/Button';

const FIELDS = [
  ['name', 'Business name'], ['website', 'Website'], ['phone', 'Phone'], ['address', 'Address'],
  ['city', 'City'], ['country', 'Country'], ['category', 'Category'], ['source_information', 'Source information'],
];
const POLLING_STATUSES = new Set(['pending', 'running']);
const cardStyle = { background: 'var(--white)', border: 'var(--border)', padding: '24px', display: 'grid', gap: '16px' };
const selectStyle = { width: '100%', minWidth: '120px', height: '38px', border: 'var(--border)', background: 'var(--white)', padding: '0 8px' };

export default function CSVImportPanel() {
  const [file, setFile] = useState(null);
  const [headers, setHeaders] = useState([]);
  const [mapping, setMapping] = useState({});
  const [job, setJob] = useState(null);
  const [permissionConfirmed, setPermissionConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!job?.id || !POLLING_STATUSES.has(job.status)) return undefined;
    const timer = window.setInterval(async () => {
      try {
        const response = await api.get(`/v1/imports/${job.id}`);
        setJob(response.data.data);
      } catch { setError('Import progress could not be loaded.'); }
    }, 1500);
    return () => window.clearInterval(timer);
  }, [job?.id, job?.status]);

  const downloadTemplate = async () => {
    setError('');
    try {
      const response = await api.get('/v1/imports/template.csv', { responseType: 'blob' });
      const url = window.URL.createObjectURL(response.data);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'leadmap-import-template.csv';
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch { setError('CSV template download failed.'); }
  };

  const uploadPreview = async (event) => {
    event.preventDefault();
    if (!file) return;
    setBusy(true); setError(''); setJob(null); setPermissionConfirmed(false);
    const form = new FormData();
    form.append('file', file);
    if (Object.keys(mapping).length) form.append('column_mapping', JSON.stringify(mapping));
    try {
      const response = await api.post('/v1/imports/preview', form);
      setJob(response.data.data);
      setHeaders(response.data.data.headers || []);
      setMapping(response.data.data.column_mapping || {});
    } catch (requestError) {
      const detail = requestError.response?.data?.detail;
      if (detail?.code === 'column_mapping_required') {
        setHeaders(detail.headers || []);
        setMapping(detail.suggested_column_mapping || {});
        setError('Choose a CSV column for Business name and Source information, then preview again.');
      } else setError(typeof detail === 'string' ? detail : 'CSV preview could not be created.');
    } finally { setBusy(false); }
  };

  const confirmImport = async () => {
    if (!job?.id || !permissionConfirmed) return;
    setBusy(true); setError('');
    try {
      const response = await api.post(`/v1/imports/${job.id}/confirm`, { permission_confirmed: true });
      setJob(response.data.data);
    } catch (requestError) {
      setError(requestError.response?.data?.detail || 'Import could not be started.');
    } finally { setBusy(false); }
  };

  const cancelImport = async () => {
    if (!job?.id) return;
    setBusy(true);
    try { setJob((await api.post(`/v1/imports/${job.id}/cancel`)).data.data); }
    catch { setError('Import cancellation could not be requested.'); }
    finally { setBusy(false); }
  };

  const clear = () => { setJob(null); setHeaders([]); setMapping({}); setPermissionConfirmed(false); setError(''); };

  return <section style={cardStyle} aria-label="CSV import">
    <header style={{ display: 'flex', justifyContent: 'space-between', gap: '16px', alignItems: 'center', flexWrap: 'wrap' }}>
      <div><h2 style={{ margin: 0, fontFamily: 'var(--font-ui)', fontSize: '16px', textTransform: 'uppercase' }}>IMPORT YOUR BUSINESS CSV</h2><p style={{ color: 'var(--gray-mid)', marginBottom: 0 }}>Only import records you have permission to use. Google, Yelp and HERE sourced records are rejected.</p></div>
      <Button variant="outline" onClick={downloadTemplate}>DOWNLOAD TEMPLATE</Button>
    </header>
    <form onSubmit={uploadPreview} style={{ display: 'grid', gap: '12px' }}>
      <label style={{ display: 'grid', gap: '8px', fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold' }}>
        SELECT CSV · 2 MB / 500 ROW LIMIT
        <input aria-label="Upload CSV file" type="file" accept=".csv,text/csv" onChange={(event) => { setFile(event.target.files?.[0] || null); clear(); }} />
      </label>
      {headers.length > 0 && <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '12px' }}>
        {FIELDS.map(([field, label]) => <label key={field} style={{ display: 'grid', gap: '6px', fontSize: '12px' }}>{label}{field === 'name' || field === 'source_information' ? ' *' : ''}
          <select aria-label={`Map ${label}`} value={mapping[field] || ''} onChange={(event) => setMapping((current) => ({ ...current, [field]: event.target.value }))} style={selectStyle}>
            <option value="">Not mapped</option>{headers.map((header) => <option key={header} value={header}>{header}</option>)}
          </select>
        </label>)}
      </div>}
      <Button type="submit" variant="primary" disabled={!file || busy || POLLING_STATUSES.has(job?.status)}>{busy ? 'WORKING…' : 'PREVIEW CSV'}</Button>
    </form>
    {error && <p role="alert" style={{ color: 'var(--red)', margin: 0 }}>{error}</p>}
    {job?.status === 'preview' && <div style={{ display: 'grid', gap: '12px' }}>
      <p style={{ margin: 0 }}><strong>{job.valid_rows}</strong> valid rows · <strong>{job.invalid_rows?.length || 0}</strong> invalid rows</p>
      {(job.preview || []).length > 0 && <div style={{ overflowX: 'auto' }}><table style={{ borderCollapse: 'collapse', width: '100%', textAlign: 'left' }}><thead><tr>{['Name', 'City', 'Country', 'Category'].map((value) => <th key={value} style={{ borderBottom: '1px solid var(--gray-light)', padding: '6px' }}>{value}</th>)}</tr></thead><tbody>{job.preview.map((row, index) => <tr key={`${row.name}-${index}`}>{['name', 'city', 'country', 'category'].map((key) => <td key={key} style={{ borderBottom: '1px solid var(--gray-light)', padding: '6px' }}>{row[key] || '—'}</td>)}</tr>)}</tbody></table></div>}
      {job.invalid_rows?.length > 0 && <details><summary>Invalid row details</summary><ul>{job.invalid_rows.map((item) => <li key={`${item.row}-${item.errors.join(',')}`}>Row {item.row}: {item.errors.join(', ')}</li>)}</ul></details>}
      <label style={{ display: 'flex', alignItems: 'flex-start', gap: '10px', lineHeight: 1.4 }}><input type="checkbox" checked={permissionConfirmed} onChange={(event) => setPermissionConfirmed(event.target.checked)} />I confirm that I have permission to use and process the uploaded records and their stated source.</label>
      <Button onClick={confirmImport} disabled={!permissionConfirmed || busy || !job.valid_rows}>CONFIRM AND IMPORT</Button>
    </div>}
    {job && !['preview'].includes(job.status) && <div aria-live="polite" style={{ display: 'flex', justifyContent: 'space-between', gap: '12px', alignItems: 'center', flexWrap: 'wrap' }}>
      <span>{job.status.toUpperCase()} · {job.processed_rows || 0}/{job.total_rows || 0} rows processed · {job.duplicate_rows || 0} duplicates</span>
      {POLLING_STATUSES.has(job.status) ? <Button variant="ghost" onClick={cancelImport} disabled={busy}>CANCEL IMPORT</Button> : <Button variant="outline" onClick={clear}>NEW IMPORT</Button>}
    </div>}
  </section>;
}
