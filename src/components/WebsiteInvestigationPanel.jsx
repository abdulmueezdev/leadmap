import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';
import Button from './ui/Button';

const states = ['source_provided', 'independently_corroborated', 'user_supplied', 'awaiting_verification', 'not_found_within_scope', 'unknown', 'absence_confirmed', 'social_profile_only'];
const style = { width: '100%', minHeight: 40, padding: 8, border: 'var(--border)' };

export default function WebsiteInvestigationPanel({ leadId }) {
  const client = useQueryClient();
  const [status, setStatus] = useState('awaiting_verification');
  const [url, setUrl] = useState('');
  const [scope, setScope] = useState('');
  const [sources, setSources] = useState('');
  const [method, setMethod] = useState('manual_web_search');
  const [rationale, setRationale] = useState('');
  const [uncertainty, setUncertainty] = useState('');
  const query = useQuery({ queryKey: ['website-investigations', leadId], queryFn: async () => (await api.get(`/v1/leads/${leadId}/website-investigations`)).data.data, enabled: Boolean(leadId), retry: false });
  const save = useMutation({ mutationFn: async () => (await api.post(`/v1/leads/${leadId}/website-investigations`, {
    status, candidate_website_url: url.trim() || null, search_scope: scope,
    sources_checked: sources.split('\n').map((item) => item.trim()).filter(Boolean), verification_method: method,
    rationale, remaining_uncertainty: uncertainty,
  })).data.data, onSuccess: () => { client.invalidateQueries({ queryKey: ['website-investigations', leadId] }); client.invalidateQueries({ queryKey: ['leads'] }); client.invalidateQueries({ queryKey: ['qualification'] }); } });
  const field = (label, value, set, props = {}) => { const { as, ...attributes } = props; const Element = as || 'input'; return <label style={{ display: 'grid', gap: 4 }}>{label}<Element style={style} value={value} onChange={(event) => set(event.target.value)} {...attributes} /></label>; };
  return <section aria-label="Website investigation" style={{ display: 'grid', gap: 12, padding: 18, background: 'var(--white)', border: 'var(--border)' }}>
    <h2 style={{ margin: 0 }}>Website research and verification</h2>
    <p>Missing provider data means unknown. Record the search scope and evidence; only direct business confirmation can establish website absence.</p>
    <form style={{ display: 'grid', gap: 10 }} onSubmit={(event) => { event.preventDefault(); save.mutate(); }}>
      <label>Website status<select aria-label="Website status" value={status} onChange={(event) => setStatus(event.target.value)} style={style}>{states.map((item) => <option key={item} value={item}>{item.replaceAll('_', ' ')}</option>)}</select></label>
      {field('Candidate website URL', url, setUrl, { type: 'url', placeholder: 'https://…' })}
      {field('Search scope', scope, setScope, { minLength: 10, maxLength: 500, required: true, placeholder: 'e.g. business name, city, official directories checked' })}
      {field('Sources checked (one URL or permitted source marker per line)', sources, setSources, { as: 'textarea' })}
      <label>Verification method<select value={method} onChange={(event) => setMethod(event.target.value)} style={style}>{['provider_source','manual_web_search','direct_business_confirmation','official_social_profile','other'].map((item) => <option key={item} value={item}>{item.replaceAll('_',' ')}</option>)}</select></label>
      {field('Rationale', rationale, setRationale, { minLength: 12, maxLength: 500, required: true })}
      {field('Remaining uncertainty', uncertainty, setUncertainty, { minLength: 3, maxLength: 500, required: true })}
      <Button type="submit" disabled={save.isPending}>SAVE RESEARCH RECORD</Button>
      {save.isError && <p role="alert">Research record was rejected. Check the URL, evidence requirements, and whether an audit is active.</p>}
    </form>
    {query.isError && <p role="alert">Website history is unavailable.</p>}
    {query.data && <><strong>Current: {query.data.website_status} · {query.data.association_status || 'association unknown'}</strong>{query.data.history.map((row) => <article key={row.id} style={{ borderTop: 'var(--border)', paddingTop: 8 }}><strong>{row.status.replaceAll('_',' ')}</strong> · {new Date(row.checked_at).toLocaleString()}<p>{row.rationale}</p><small>Scope: {row.search_scope} · Sources: {(row.sources_checked || []).join(', ') || 'none recorded'} · Uncertainty: {row.remaining_uncertainty}</small></article>)}</>}
  </section>;
}
