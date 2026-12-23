import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';
import Button from './ui/Button';
import Input from './ui/Input';
import { humanizeIdentifier, qualificationStatusLabel } from '../lib/presentation';

const qualification = '/v1/qualification';
const get = async (path) => (await api.get(qualification + path)).data;
const write = async (path, data, method = 'post') => (await api[method](qualification + path, data)).data.data;
const label = (name) => humanizeIdentifier(name);
const score = (value) => value ?? 'Unavailable';
const choices = ['qualified', 'promising', 'research_needed', 'low_opportunity', 'outside_target', 'excluded'];
const services = ['new_website_development', 'website_redesign', 'mobile_optimization',
  'website_performance_optimization', 'technical_seo', 'booking_system_integration',
  'contact_inquiry_improvements', 'online_ordering', 'website_maintenance'];
const panel = { padding: '18px', border: 'var(--border)', background: 'var(--white)', display: 'grid', gap: '10px' };
const grid = { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '12px' };
const list = (value) => value.split(',').map((term) => term.trim()).filter(Boolean);

function ProfileForm({ profile, presets, onSaved }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState(profile?.name ?? '');
  const [enabled, setEnabled] = useState(profile?.services ?? []);
  const [fields, setFields] = useState(Object.fromEntries(
    ['countries', 'cities', 'categories', 'excluded_categories', 'excluded_businesses', 'preferred_channels', 'preferred_opportunities']
      .map((key) => [key, (profile?.[key] ?? []).join(', ')]),
  ));
  const [complete, setComplete] = useState(profile?.require_complete_audit ?? false);
  const [minimum, setMinimum] = useState(profile?.min_evidence ?? 70);
  const [weights, setWeights] = useState(profile?.weights ?? { opportunity: 65, contactability: 15, fit: 20 });
  const mutation = useMutation({
    mutationFn: () => write(profile ? '/profiles/' + profile.id : '/profiles', {
      name, services: enabled, min_evidence: Number(minimum), require_complete_audit: complete,
      weights: Object.fromEntries(Object.entries(weights).map(([key, value]) => [key, Number(value)])),
      ...Object.fromEntries(Object.entries(fields).map(([key, value]) => [key, list(value)])),
    }, profile ? 'put' : 'post'),
    onSuccess: (result) => { queryClient.invalidateQueries({ queryKey: ['qualification'] }); onSaved(result.id); },
  });
  const applyPreset = (event) => {
    const preset = presets.find((item) => item.name === event.target.value);
    if (preset) { setName(preset.name); setEnabled(preset.services); }
  };
  return <form aria-label="Qualification profile editor" noValidate style={panel} onSubmit={(event) => { event.preventDefault(); mutation.mutate(); }}>
    {!profile && <label>Profile preset <select aria-label="Profile preset" onChange={applyPreset} defaultValue="">
      <option value="">Custom profile</option>{presets.map((item) => <option key={item.name}>{item.name}</option>)}
    </select></label>}
    <Input label="Profile name" aria-label="Profile name" value={name} onChange={(event) => setName(event.target.value)} maxLength={120} required />
    <fieldset style={grid}>
      <legend>Offered services</legend>
      {services.map((service) => <label key={service}>
        <input type="checkbox" checked={enabled.includes(service)} onChange={(event) => setEnabled(event.target.checked
          ? [...enabled, service] : enabled.filter((value) => value !== service))} /> {label(service)}
      </label>)}
    </fieldset>
    <details>
      <summary>Targeting, exclusions and priority preferences</summary>
      <div style={grid}>
        {Object.entries(fields).map(([key, value]) => <Input key={key} label={label(key) + ' (comma-separated)'} value={value}
          onChange={(event) => setFields({ ...fields, [key]: event.target.value })} />)}
        <Input label="Minimum evidence" type="number" min={70} max={95} value={minimum}
          onChange={(event) => setMinimum(event.target.value)} />
        {Object.entries(weights).map(([key, value]) => <Input key={key} label={key + ' weight'} type="number" value={value}
          onChange={(event) => setWeights({ ...weights, [key]: event.target.value })} />)}
      </div>
      <label><input type="checkbox" checked={complete} onChange={(event) => setComplete(event.target.checked)} /> Require a complete static audit</label>
    </details>
    <div><Button type="submit" disabled={!enabled.length || !name.trim() || mutation.isPending}>SAVE PROFILE</Button></div>
    {mutation.isError && <small role="alert">Profile could not save. Check the offered services, target values and weight bounds. Weights must total 100.</small>}
  </form>;
}

function ProfilePicker({ profiles, selected, select, edit, setEdit }) {
  return <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px' }}>
    <label>Ideal customer profile <select aria-label="Ideal customer profile" value={selected || ''} onChange={(event) => { select(event.target.value); setEdit(null); }}>
      <option value="">Select a profile</option>
      {profiles.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}
    </select></label>
    <Button type="button" variant="outline" onClick={() => setEdit(edit === 'new' ? null : 'new')}>NEW PROFILE</Button>
    {selected && <Button type="button" variant="outline" onClick={() => setEdit(edit === 'edit' ? null : 'edit')}>EDIT PROFILE</Button>}
  </div>;
}

function useProfiles(initialProfileId) {
  const [selected, select] = useState(initialProfileId || null);
  const [edit, setEdit] = useState(null);
  const profiles = useQuery({ queryKey: ['qualification', 'profiles'], queryFn: () => get('/profiles'), retry: false });
  const profileList = profiles.data?.data ?? [];
  const selectedId = selected === null ? profileList[0]?.id : selected;
  return { profiles, profileList, selectedId, select, edit, setEdit,
    picker: <ProfilePicker profiles={profileList} selected={selectedId} select={select} edit={edit} setEdit={setEdit} />,
    editor: edit && <ProfileForm key={edit + selectedId} profile={edit === 'edit' ? profileList.find((p) => p.id === selectedId) : null}
      presets={profiles.data?.meta?.presets ?? []} onSaved={(id) => { select(id); setEdit(null); }} />,
  };
}

function ServiceReview({ outcome, result, onChange }) {
  const [state, setState] = useState('research');
  const [reason, setReason] = useState('');
  const [observation, setObservation] = useState('');
  const mutation = useMutation({
    mutationFn: () => write('/results/' + result.id + '/services/' + outcome.service + '/reviews', { state, reason, observation }),
    onSuccess: () => { setReason(''); setObservation(''); onChange(); },
  });
  return <form style={grid} onSubmit={(event) => { event.preventDefault(); mutation.mutate(); }}>
    <label>Assessment <select value={state} onChange={(event) => setState(event.target.value)}>
      <option value="research">Further research</option><option value="confirmed">Confirm</option><option value="dismissed">Dismiss</option>
    </select></label>
    <Input label="Review reason" aria-label="Qualification review reason" value={reason} onChange={(event) => setReason(event.target.value)} maxLength={500} required />
    <Input label="Supporting observation" value={observation} onChange={(event) => setObservation(event.target.value)} maxLength={500} />
    <div><Button type="submit" aria-label="Save qualification assessment" disabled={!reason.trim() || mutation.isPending}>SAVE ASSESSMENT</Button>
      {mutation.isError && <small role="alert">Assessment could not save. Refresh the qualification and retry.</small>}</div>
  </form>;
}

export function LeadQualification({ lead, profileId }) {
  const context = useProfiles(profileId);
  const { selectedId } = context;
  const queryClient = useQueryClient();
  const path = '/profiles/' + selectedId + '/leads/' + lead.id;
  const query = useQuery({ queryKey: ['qualification', 'lead', selectedId, lead.id], queryFn: () => get(path), enabled: !!selectedId, retry: false });
  const record = query.data?.data;
  const current = record?.current;
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['qualification'] });
  const save = useMutation({ mutationFn: () => write(path), onSuccess: refresh });
  const audit = useQuery({
    queryKey: ['qualification', 'evidence', current?.audit_id],
    queryFn: async () => (await api.get('/v1/website-audits/' + current.audit_id)).data.data,
    enabled: Boolean(current?.audit_id && current?.services.some((item) => item.evidence_ids.length)), retry: false,
  });
  return <section aria-label="Lead qualification" style={panel}>
    <h2 style={{ margin: 0 }}>Lead qualification</h2>
    {context.picker}{context.editor}
    {!selectedId && <p>Choose or create a customer profile to evaluate this lead.</p>}
    {(query.isError || context.profiles.isError) && <p role="alert">Qualification is temporarily unavailable.</p>}
    {current && <>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px', flexWrap: 'wrap' }}>
        <strong>{qualificationStatusLabel(current.status)} · Priority {score(current.priority.value)}</strong>
        <Button aria-label="Save current qualification" onClick={() => save.mutate()} disabled={save.isPending}>SAVE CURRENT QUALIFICATION</Button>
      </div>
      {save.isError && <p role="alert">Qualification could not be saved.</p>}
      <small>Audit evidence: {humanizeIdentifier(current.audit_freshness)}</small>
      <small>Buying interest: not assessed. A user assessment is attested evidence, not an independent review.</small>
      <div style={grid}>
        {[['Opportunity', current.opportunity], ['Evidence confidence', current.confidence],
          ['Contactability', current.contactability], ['Customer profile fit', current.fit]].map(([name, item]) =>
          <div key={name}><strong>{name} · {score(item.value)}</strong><p>{item.explanation}</p></div>)}
      </div>
      {current.contactability.evidence.length > 0 && <details>
        <summary>Published inquiry channels</summary>
        <ul>{current.contactability.evidence.map((channel) => <li key={channel.channel + channel.source}>
          {label(channel.channel)} · {label(channel.source)} · {channel.observed_at ? new Date(channel.observed_at).toLocaleDateString() : 'Date unknown'}
          {' · '}{channel.usage}
        </li>)}</ul>
      </details>}
      {current.fit.evidence.length > 0 && <details>
        <summary>Customer profile match details</summary>
        <ul>{current.fit.evidence.map((item) => <li key={item.attribute}>
          {item.attribute} · observed {Array.isArray(item.observed) ? item.observed.join(', ') : item.observed || 'unknown'}
          {' · '}target {item.targets.join(', ')}
        </li>)}</ul>
      </details>}
      {current.services.map((item) => <article key={item.service} style={{ borderTop: 'var(--border)', paddingTop: '8px' }}>
        <strong>{label(item.service)} · {label(item.status)}</strong>
        <small>Evidence basis: {label(item.evidence_class)} · buying interest {label(item.buying_interest)}</small>
        <p>{item.reason} {item.next_investigation}</p>
        <small>{item.limitations.join(' ')}</small>
        {item.evidence_ids.length > 0 && <details>
          <summary data-testid="qualification-findings">Qualification findings ({item.evidence_ids.length})</summary>
          {(audit.data?.findings || []).filter((finding) => item.evidence_ids.includes(finding.id)).map((finding) => <p key={finding.id}>
            <strong>{finding.title}</strong> · {finding.observation}{' '}
            {finding.source_url && <a href={finding.source_url} target="_blank" rel="noreferrer">Evidence page</a>}
          </p>)}
        </details>}
        {item.review && <p role="status">User assessment (attested) · {label(item.review.state)} · {item.review.reason}</p>}
        {current.id && current.status !== 'outside_target' && <ServiceReview outcome={item} result={current} onChange={refresh} />}
      </article>)}
      <details><summary>Qualification history ({record.history.length})</summary>
        {record.history.map((row) => <p key={row.id}>
          {new Date(row.calculated_at).toLocaleString()} · {label(row.status)} ·
          {' '}priority {score(row.priority.value)} · {row.stale ? 'Historical' : 'Current'} · revision {row.profile_revision}
        </p>)}
      </details>
    </>}
  </section>;
}

export function QualificationQueue() {
  const context = useProfiles();
  const { selectedId } = context;
  const [open, setOpen] = useState(false);
  const [service, setService] = useState('');
  const [status, setStatus] = useState('');
  const [selected, setSelected] = useState([]);
  const [batchId, setBatchId] = useState(null);
  const queryClient = useQueryClient();
  const queueParams = new URLSearchParams({ ...(service ? { service } : {}), ...(status ? { status } : {}) });
  const queue = useQuery({ queryKey: ['qualification', 'queue', selectedId, service, status],
    queryFn: () => get('/profiles/' + selectedId + '/queue?' + queueParams), enabled: open && !!selectedId, retry: false });
  const batch = useQuery({ queryKey: ['qualification', 'batch', batchId],
    queryFn: () => get('/batches/' + batchId), enabled: Boolean(batchId),
    refetchInterval: (query) => ['pending', 'running'].includes(query.state.data?.data?.status) ? 1000 : false });
  const batchRow = batch.data?.data;
  const process = useMutation({
    mutationFn: () => write('/profiles/' + selectedId + '/batches', { request_key: crypto.randomUUID(), place_ids: selected }),
    onSuccess: (row) => { setBatchId(row.id); queryClient.setQueryData(['qualification', 'batch', row.id], { data: row }); },
  });
  const cancel = useMutation({ mutationFn: () => write('/batches/' + batchId + '/cancel'),
    onSuccess: (row) => queryClient.setQueryData(['qualification', 'batch', row.id], { data: row }) });
  return <section aria-label="Qualification queue" style={panel}>
    <div><Button aria-label="Toggle qualification queue" variant="outline" onClick={() => setOpen(!open)}>{open ? 'HIDE QUALIFICATION QUEUE' : 'OPEN QUALIFICATION QUEUE'}</Button></div>
    {open && <>{context.picker}{context.editor}
      <div style={grid}>
        <label>Qualification status <select value={status} onChange={(event) => setStatus(event.target.value)}>
          <option value="">Any status</option>{choices.map((choice) => <option key={choice} value={choice}>{label(choice)}</option>)}
        </select></label>
        <label>Service <select value={service} onChange={(event) => setService(event.target.value)}>
          <option value="">All offered services</option>{services.map((choice) => <option key={choice} value={choice}>{label(choice)}</option>)}
        </select></label>
      </div>
      <div><Button disabled={!selectedId || !selected.length || process.isPending || ['pending', 'running'].includes(batchRow?.status)}
        onClick={() => process.mutate()}>SAVE SELECTED QUALIFICATIONS</Button></div>
      <small>Select up to 20. The worker uses existing evidence and processes one lead at a time.</small>
      {batchRow && <div role="status">Qualification batch: {humanizeIdentifier(batchRow.status)} · {batchRow.processed} of {batchRow.total}
        {batchRow.error_code && ' · The request stopped before completion.'}
        {['pending', 'running'].includes(batchRow.status) && <Button variant="outline" onClick={() => cancel.mutate()}>CANCEL BATCH</Button>}
        {batchRow.items.some((item) => item.status === 'failed') && <ul>{batchRow.items.filter((item) => item.status === 'failed').map((item) =>
          <li key={item.place_id}><Link to={'/leads/' + item.place_id}>Lead</Link> · Qualification could not complete; refresh to review the available evidence.</li>)}</ul>}
      </div>}
      {(queue.isError || process.isError) && <p role="alert">The qualification request could not complete.</p>}
      {queue.data?.meta?.truncated && <small>Showing the latest 100 permitted leads before filtering.</small>}
      {queue.data?.data?.length ? <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%' }}>
          <thead><tr>{['Select', 'Business', 'Qualification', 'Priority', 'Service', 'Confidence', 'Contactability', 'Fit', 'Audit'].map((value) => <th key={value}>{value}</th>)}</tr></thead>
          <tbody>{queue.data.data.map((row) => <tr key={row.place_id}>
            <td><input type="checkbox" aria-label={'Select ' + row.name} checked={selected.includes(row.place_id)} disabled={!selected.includes(row.place_id) && selected.length >= 20}
              onChange={(event) => setSelected(event.target.checked ? [...selected, row.place_id] : selected.filter((id) => id !== row.place_id))} /></td>
            <td><Link to={'/leads/' + row.place_id}>{row.name}</Link><br /><small>{row.city}</small></td>
          <td>{qualificationStatusLabel(row.classification)}</td><td>{score(row.eligible_priority)}</td><td>{label(service || row.primary_service)}</td>
            <td>{score((service ? row.services.find((item) => item.service === service)?.confidence : row.confidence)?.value)}</td>
            <td>{score(row.contactability.value)}</td><td>{score(row.fit.value)}</td><td>{humanizeIdentifier(row.audit_freshness)}</td>
          </tr>)}</tbody>
        </table>
      </div> : <p>{selectedId ? (queue.isLoading ? 'Loading qualification…' : 'No leads match these filters.') : 'Choose or create a profile to show current qualifications.'}</p>}
    </>}
  </section>;
}
