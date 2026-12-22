import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import Button from './ui/Button';
import Input from './ui/Input';
import { humanizeIdentifier } from '../lib/presentation';
import {
  useAddProspectNote, useArchiveProspect, useChangeProspectStage,
  useDeleteProspect, useProspect, useProspectByPlace, useRestoreProspect,
  useSaveProspect, useUpdateProspect,
} from '../hooks/useProspects';

const SERVICES = [
  'new_website_development', 'website_redesign', 'mobile_optimization',
  'website_performance_optimization', 'technical_seo', 'booking_system_integration',
  'contact_inquiry_improvements', 'online_ordering', 'website_maintenance',
];
const STAGES = {
  saved_for_research: 'Saved for research', research_in_progress: 'Research in progress',
  research_reviewed: 'Research reviewed', contact_planned: 'Contact planned', contacted: 'Contacted',
  in_discussion: 'In discussion', proposal_prepared: 'Proposal prepared', won: 'Won', lost: 'Lost', archived: 'Archived',
};
const TRANSITIONS = {
  saved_for_research: ['research_in_progress'], research_in_progress: ['saved_for_research', 'research_reviewed'],
  research_reviewed: ['research_in_progress', 'contact_planned', 'won', 'lost'],
  contact_planned: ['research_reviewed', 'contacted'], contacted: ['research_reviewed', 'in_discussion', 'lost'],
  in_discussion: ['contacted', 'proposal_prepared', 'won', 'lost'],
  proposal_prepared: ['in_discussion', 'won', 'lost'], won: [], lost: [], archived: [],
};
const cardStyle = { padding: '20px', background: 'var(--white)', border: 'var(--border)', display: 'grid', gap: '14px' };
const fieldStyle = { display: 'grid', gap: '6px', fontFamily: 'var(--font-ui)', fontSize: '13px' };

const localDateTime = (value) => {
  if (!value) return '';
  const date = new Date(value);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
};
const formatEvent = (event) => {
  if (event.event_type === 'note_added') return 'Research note added';
  if (event.event_type === 'stage_changed') return `Stage changed to ${STAGES[event.payload?.to] || 'updated'}`;
  if (event.event_type === 'created') return 'Saved for research';
  if (event.event_type === 'archived') return 'Archived by you';
  if (event.event_type === 'restored') return 'Restored by you';
  const labels = { priority_changed: 'User priority updated', service_interests_changed: 'Service interests updated',
    next_action_changed: 'Next research action updated', follow_up_changed: 'Follow-up date updated' };
  return labels[event.event_type] || 'Prospect updated';
};

export default function ProspectManagementPanel({ lead }) {
  const lookup = useProspectByPlace(lead.id);
  const detail = useProspect(lookup.data?.id);
  const prospect = detail.data || lookup.data;
  const save = useSaveProspect();
  const update = useUpdateProspect();
  const changeStage = useChangeProspectStage();
  const addNote = useAddProspectNote();
  const archive = useArchiveProspect();
  const restore = useRestoreProspect();
  const remove = useDeleteProspect();
  const [priority, setPriority] = useState('normal');
  const [services, setServices] = useState([]);
  const [nextAction, setNextAction] = useState('');
  const [followUp, setFollowUp] = useState('');
  const [note, setNote] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (!prospect) return;
    setPriority(prospect.priority || 'normal');
    setServices(prospect.service_interests || []);
    setNextAction(prospect.next_action || '');
    setFollowUp(localDateTime(prospect.follow_up_at));
  }, [prospect]);

  const saveDraft = async () => {
    setError(''); setMessage('');
    try {
      const payload = await update.mutateAsync({ id: prospect.id, patch: {
        version: prospect.version, priority, service_interests: services,
        next_action: nextAction.trim() || null,
        follow_up_at: followUp ? new Date(followUp).toISOString() : null,
      } });
      setPriority(payload.priority); setServices(payload.service_interests || []);
      setNextAction(payload.next_action || ''); setFollowUp(localDateTime(payload.follow_up_at));
      setMessage('Prospect details saved.');
    } catch {
      setPriority(prospect.priority || 'normal'); setServices(prospect.service_interests || []);
      setNextAction(prospect.next_action || ''); setFollowUp(localDateTime(prospect.follow_up_at));
      setError('Your changes were not saved. The previous saved values have been restored; refresh and try again.');
    }
  };

  const transitionOptions = prospect ? [prospect.stage, ...(TRANSITIONS[prospect.stage] || [])] : [];

  if (lead.suppressed) return null;
  if (lookup.isLoading) return <section aria-label="Prospect management" style={cardStyle}><p role="status">Checking saved prospect…</p></section>;
  if (lookup.isError) return <section aria-label="Prospect management" style={cardStyle}><h2>Prospect workspace</h2><p role="alert">Prospect status is unavailable. Retry this page before changing it.</p></section>;

  if (!prospect) return <section aria-label="Prospect management" style={cardStyle}>
    <h2 style={{ margin: 0 }}>Prospect workspace</h2>
    <p style={{ margin: 0 }}>Save this existing business record to track research and your manual follow-up plan.</p>
    <div><Button type="button" disabled={save.isPending} onClick={() => { setError(''); save.mutate(lead.id, { onSuccess: () => setMessage('Business saved to your prospect pipeline.'), onError: () => setError('This business could not be saved. Refresh the page and try again.') }); }}>SAVE AS PROSPECT</Button></div>
    {message && <p role="status">{message}</p>}{error && <p role="alert">{error}</p>}
  </section>;

  const stageError = changeStage.isError ? (changeStage.error?.response?.data?.detail || 'The stage could not be changed. Refresh and try again.') : '';
  const mutationError = error || stageError || (archive.isError || restore.isError || remove.isError ? 'That prospect action failed. The saved record is unchanged.' : '');
  const submitNote = async (event) => {
    event.preventDefault(); setError(''); setMessage('');
    try { await addNote.mutateAsync({ id: prospect.id, note }); setNote(''); setMessage('Research note saved as your own entry.'); }
    catch { setError('The note was not saved. Your previous activity history is unchanged.'); }
  };
  const confirmDelete = () => {
    if (!window.confirm('Remove this prospect from your pipeline? The canonical business record and research evidence remain available in Leads.')) return;
    remove.mutate(prospect.id, { onError: () => setError('The prospect could not be removed. No business data was deleted.') });
  };

  return <section aria-label="Prospect management" style={{ ...cardStyle, marginTop: '8px' }}>
    <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '12px' }}>
      <div><h2 style={{ margin: 0 }}>Prospect workspace</h2><small>User-entered pipeline details stay separate from independent evidence and qualification.</small></div>
      <Link to="/prospects">Open pipeline</Link>
    </header>
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '14px' }}>
      <label style={fieldStyle}>Pipeline stage
        <select aria-label="Prospect pipeline stage" value={prospect.stage} disabled={prospect.stage === 'archived' || changeStage.isPending}
          onChange={(event) => changeStage.mutate({ id: prospect.id, stage: event.target.value, version: prospect.version })}>
          {transitionOptions.map((stage) => <option key={stage} value={stage}>{STAGES[stage]}</option>)}
        </select>
      </label>
      <label style={fieldStyle}>Your priority
        <select aria-label="Your prospect priority" value={priority} onChange={(event) => setPriority(event.target.value)}>
          <option value="low">Low</option><option value="normal">Normal</option><option value="high">High</option>
        </select>
      </label>
      <div style={fieldStyle}><label htmlFor="prospect-next-action">Next research action</label>
        <Input id="prospect-next-action" aria-label="Next research action" maxLength={500} value={nextAction} onChange={(event) => setNextAction(event.target.value)} placeholder="What will you verify next?" />
      </div>
      <label style={fieldStyle}>Optional follow-up date and time
        <input aria-label="Follow-up date and time" type="datetime-local" value={followUp} onChange={(event) => setFollowUp(event.target.value)} />
      </label>
    </div>
    <fieldset style={{ border: '1px solid var(--gray-light)', padding: '12px', display: 'flex', flexWrap: 'wrap', gap: '12px' }}>
      <legend>Services you are researching</legend>
      {SERVICES.map((service) => <label key={service} style={{ display: 'inline-flex', gap: '6px', alignItems: 'center' }}>
        <input type="checkbox" checked={services.includes(service)} onChange={(event) => setServices(event.target.checked ? [...services, service] : services.filter((item) => item !== service))} />
        {humanizeIdentifier(service)}
      </label>)}
    </fieldset>
    <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
      <Button type="button" onClick={saveDraft} disabled={update.isPending}>SAVE PROSPECT DETAILS</Button>
      {prospect.stage === 'archived'
        ? <Button type="button" variant="outline" disabled={restore.isPending} onClick={() => restore.mutate(prospect.id)}>RESTORE</Button>
        : <Button type="button" variant="outline" disabled={archive.isPending} onClick={() => archive.mutate(prospect.id)}>ARCHIVE</Button>}
      <Button type="button" variant="destructive" disabled={remove.isPending} onClick={confirmDelete}>REMOVE FROM PIPELINE</Button>
    </div>
    <form onSubmit={submitNote} style={{ display: 'grid', gap: '8px' }}>
      <label style={fieldStyle} htmlFor="prospect-note">Research note · your entry only</label>
      <textarea id="prospect-note" value={note} maxLength={3000} onChange={(event) => setNote(event.target.value)} rows={3} placeholder="Record what you checked or what remains uncertain." />
      <div><Button type="submit" variant="outline" disabled={!note.trim() || addNote.isPending}>ADD NOTE TO HISTORY</Button></div>
    </form>
    <div>
      <h3>Recent prospect activity</h3>
      <p><small>These notes and pipeline actions are user-entered records. They are not independent evidence or proof of business contact.</small></p>
      {detail.isLoading && <p role="status">Loading activity history…</p>}
      {detail.isError && <p role="alert">Activity history is unavailable.</p>}
      {!detail.isLoading && !detail.isError && <ol style={{ display: 'grid', gap: '10px', paddingLeft: '22px' }}>
        {(detail.data?.activity || []).map((event) => <li key={event.id}>
          <strong>{formatEvent(event)}</strong> · <time dateTime={event.created_at}>{new Date(event.created_at).toLocaleString()}</time>
          {event.event_type === 'note_added' && <p style={{ margin: '4px 0' }}>{event.payload.note}</p>}
          <small>Your entry · not independent evidence</small>
        </li>)}
        {detail.data?.activity?.length === 0 && <li>No activity recorded yet.</li>}
      </ol>}
    </div>
    {message && <p role="status">{message}</p>}{mutationError && <p role="alert">{mutationError}</p>}
  </section>;
}
