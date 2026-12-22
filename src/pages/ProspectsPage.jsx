import React, { useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import Button from '../components/ui/Button';
import Input from '../components/ui/Input';
import { humanizeIdentifier } from '../lib/presentation';
import {
  useArchiveProspect, useChangeProspectStage, useDeleteProspect,
  useProspectDashboard, useProspects, useRestoreProspect,
} from '../hooks/useProspects';

const STAGES = [
  ['saved_for_research', 'Saved for research'], ['research_in_progress', 'Research in progress'],
  ['research_reviewed', 'Research reviewed'], ['contact_planned', 'Contact planned'],
  ['contacted', 'Contacted'], ['in_discussion', 'In discussion'], ['proposal_prepared', 'Proposal prepared'],
  ['won', 'Won'], ['lost', 'Lost'], ['archived', 'Archived'],
];
const TRANSITIONS = {
  saved_for_research: ['research_in_progress'], research_in_progress: ['saved_for_research', 'research_reviewed'],
  research_reviewed: ['research_in_progress', 'contact_planned', 'won', 'lost'],
  contact_planned: ['research_reviewed', 'contacted'], contacted: ['research_reviewed', 'in_discussion', 'lost'],
  in_discussion: ['contacted', 'proposal_prepared', 'won', 'lost'],
  proposal_prepared: ['in_discussion', 'won', 'lost'], won: [], lost: [], archived: [],
};
const panel = { border: 'var(--border)', background: 'var(--white)', padding: '16px', display: 'grid', gap: '10px' };
const field = { minHeight: '44px', padding: '8px 10px', border: 'var(--border)', background: 'var(--white)', font: 'inherit' };
const labelFor = (stage) => STAGES.find(([key]) => key === stage)?.[1] || 'Unknown stage';

function ProspectCard({ item, changeStage, archive, restore, remove, returnTo }) {
  const options = item.stage === 'archived' ? ['archived'] : [item.stage, ...(TRANSITIONS[item.stage] || [])];
  const deleteRecord = () => {
    if (window.confirm('Remove this prospect from your pipeline? The business record and research evidence will remain in Leads.')) remove.mutate(item.id);
  };
  return <article style={panel}>
    <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '10px' }}>
      <div>
        <h3 style={{ margin: 0, fontSize: '18px' }}><Link to={`/leads/${item.place_id}`} state={{ returnTo }}>{item.name}</Link></h3>
        <p style={{ margin: '4px 0', color: 'var(--gray-dark)' }}>{[item.city, humanizeIdentifier(item.category, '')].filter(Boolean).join(' · ')}</p>
      </div>
      <span aria-label={`Your priority: ${item.priority}`}>Your priority: {humanizeIdentifier(item.priority)}</span>
    </header>
    <p style={{ margin: 0 }}><strong>Services:</strong> {item.service_interests.length ? item.service_interests.map(humanizeIdentifier).join(', ') : 'None selected'}</p>
    {item.next_action && <p style={{ margin: 0 }}><strong>Next:</strong> {item.next_action}</p>}
    {item.follow_up_at && <p style={{ margin: 0 }}><strong>Follow-up:</strong> <time dateTime={item.follow_up_at}>{new Date(item.follow_up_at).toLocaleString()}</time></p>}
    <label style={{ display: 'grid', gap: '6px', fontFamily: 'var(--font-ui)' }}>
      Pipeline stage
      <select aria-label={`Pipeline stage for ${item.name}`} value={item.stage} disabled={item.stage === 'archived' || changeStage.isPending} style={field}
        onChange={(event) => changeStage.mutate({ id: item.id, stage: event.target.value, version: item.version })}>
        {options.map((stage) => <option key={stage} value={stage}>{labelFor(stage)}</option>)}
      </select>
    </label>
    <small>Stage and priority are your manual records; they are not independent business evidence.</small>
    <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
      {item.stage === 'archived'
        ? <Button size="sm" variant="outline" onClick={() => restore.mutate(item.id)}>RESTORE</Button>
        : <Button size="sm" variant="outline" onClick={() => archive.mutate(item.id)}>ARCHIVE</Button>}
      <Button size="sm" variant="destructive" onClick={deleteRecord}>REMOVE</Button>
    </div>
  </article>;
}

export default function ProspectsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const location = useLocation();
  const returnTo = `${location.pathname}${location.search}`;
  const [search, setSearch] = useState(searchParams.get('search') || '');
  const [view, setView] = useState('list');
  const [priority, setPriority] = useState('');
  const [service, setService] = useState('');
  const [includeArchived, setIncludeArchived] = useState(searchParams.get('include_archived') === 'true');
  const searchParam = searchParams.get('search') || '';
  const archivedParam = searchParams.get('include_archived') === 'true';
  useEffect(() => setSearch(searchParam), [searchParam]);
  useEffect(() => setIncludeArchived(archivedParam), [archivedParam]);
  const stage = searchParams.get('stage') || '';
  const followUp = searchParams.get('follow_up') || '';
  const filters = useMemo(() => ({ search: search.trim(), stage, priority, service, follow_up: followUp,
    include_archived: includeArchived || undefined, limit: 200 }), [search, stage, priority, service, followUp, includeArchived]);
  const query = useProspects(filters);
  const dashboard = useProspectDashboard();
  const changeStage = useChangeProspectStage();
  const archive = useArchiveProspect();
  const restore = useRestoreProspect();
  const remove = useDeleteProspect();
  const items = query.data?.items || [];
  const updateParams = (key, value) => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set(key, value); else next.delete(key);
    setSearchParams(next, { replace: true });
  };
  const clearFilters = () => {
    setSearch(''); setPriority(''); setService(''); setIncludeArchived(false); setSearchParams({}, { replace: true });
  };

  return <main style={{ display: 'grid', gap: '22px', maxWidth: '1500px', margin: '0 auto' }}>
    <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: '12px' }}>
      <div><p style={{ margin: 0, color: 'var(--gray-dark)' }}>Manual research and follow-up workspace</p>
        <h1 style={{ margin: '4px 0', fontFamily: 'var(--font-heading)', fontSize: '38px' }}>PROSPECT PIPELINE</h1></div>
      <Link to="/discover">Discover businesses</Link>
    </header>

    <section aria-label="Prospect pipeline stage counts" style={{ display: 'flex', gap: '8px', overflowX: 'auto', paddingBottom: '4px' }}>
      {STAGES.filter(([key]) => key !== 'archived' || includeArchived).map(([key, label]) => <button key={key} type="button"
        aria-pressed={stage === key} onClick={() => updateParams('stage', stage === key ? '' : key)}
        style={{ ...field, cursor: 'pointer', minWidth: '148px', textAlign: 'left', borderColor: stage === key ? 'var(--red)' : 'var(--gray-light)' }}>
        <strong>{dashboard.data?.stage_counts?.[key] ?? (dashboard.isLoading ? '…' : 0)}</strong><br /><span>{label}</span>
      </button>)}
    </section>

    <section aria-label="Prospect filters" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '12px', alignItems: 'end' }}>
      <Input label="Search prospects" value={search} onChange={(event) => { setSearch(event.target.value); updateParams('search', event.target.value); }} placeholder="Business, city, category" />
      <label style={{ display: 'grid', gap: '6px' }}>Stage
        <select style={field} value={stage} onChange={(event) => updateParams('stage', event.target.value)}><option value="">All active stages</option>{STAGES.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>
      </label>
      <label style={{ display: 'grid', gap: '6px' }}>Your priority
        <select style={field} value={priority} onChange={(event) => setPriority(event.target.value)}><option value="">All priorities</option><option value="high">High</option><option value="normal">Normal</option><option value="low">Low</option></select>
      </label>
      <label style={{ display: 'grid', gap: '6px' }}>Service interest
        <select style={field} value={service} onChange={(event) => setService(event.target.value)}><option value="">All services</option>
          {['new_website_development', 'website_redesign', 'mobile_optimization', 'website_performance_optimization', 'technical_seo', 'booking_system_integration', 'contact_inquiry_improvements', 'online_ordering', 'website_maintenance'].map((key) => <option key={key} value={key}>{humanizeIdentifier(key)}</option>)}
        </select>
      </label>
      <label style={{ display: 'grid', gap: '6px' }}>Follow-up
        <select style={field} value={followUp} onChange={(event) => updateParams('follow_up', event.target.value)}><option value="">Any date</option><option value="due">Due or overdue</option><option value="upcoming">Next 7 days</option></select>
      </label>
      <label style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', minHeight: '44px' }}><input type="checkbox" checked={includeArchived} onChange={(event) => { setIncludeArchived(event.target.checked); updateParams('include_archived', event.target.checked ? 'true' : ''); }} /> Include archived</label>
      <Button variant="outline" onClick={clearFilters}>CLEAR FILTERS</Button>
    </section>

    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' }}>
      <p style={{ margin: 0 }} aria-live="polite">{query.isLoading ? 'Loading prospects…' : `${query.data?.total ?? 0} prospect${query.data?.total === 1 ? '' : 's'}`}</p>
      <div role="group" aria-label="Prospect display mode" style={{ display: 'flex', gap: '8px' }}>
        <Button type="button" variant={view === 'list' ? 'primary' : 'outline'} aria-pressed={view === 'list'} onClick={() => setView('list')}>LIST</Button>
        <Button type="button" variant={view === 'pipeline' ? 'primary' : 'outline'} aria-pressed={view === 'pipeline'} onClick={() => setView('pipeline')}>PIPELINE</Button>
      </div>
    </div>

    {query.isError && <section role="alert" style={panel}><p>Prospects are temporarily unavailable. Your existing records were not changed.</p><Button variant="outline" onClick={() => query.refetch()}>RETRY</Button></section>}
    {changeStage.isError && <p role="alert">Stage update was rejected. The previous value has been restored. Refresh and review the current stage.</p>}
    {archive.isError || restore.isError || remove.isError ? <p role="alert">That prospect action failed. The saved business record is unchanged.</p> : null}
    {!query.isLoading && !query.isError && items.length === 0 && <section style={panel}>
      <h2 style={{ margin: 0 }}>{stage || followUp ? 'No prospects match these filters' : 'Your prospect pipeline is empty'}</h2>
      <p style={{ margin: 0 }}>{stage || followUp ? 'Clear a filter or choose another stage to see saved prospects.' : 'Discover businesses, open their details, and save the ones you want to research.'}</p>
      {stage || followUp ? <Button variant="outline" onClick={clearFilters}>CLEAR FILTERS</Button> : <Link to="/discover">Go to Discover</Link>}
    </section>}

    {!query.isLoading && !query.isError && items.length > 0 && view === 'list' && <ul aria-label="Saved prospects" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(310px, 1fr))', gap: '14px', listStyle: 'none', padding: 0, margin: 0 }}>
      {items.map((item) => <li key={item.id}><ProspectCard {...{ item, changeStage, archive, restore, remove, returnTo }} /></li>)}
    </ul>}

    {!query.isLoading && !query.isError && items.length > 0 && view === 'pipeline' && <section aria-label="Pipeline columns" style={{ display: 'flex', gap: '14px', overflowX: 'auto', alignItems: 'start', paddingBottom: '8px' }}>
      {STAGES.filter(([key]) => includeArchived || key !== 'archived').map(([key, label]) => {
        const inStage = items.filter((item) => item.stage === key);
        return <section key={key} aria-label={`${label}, ${inStage.length} prospects`} style={{ background: 'var(--gray-light)', padding: '10px', display: 'grid', gap: '10px', minHeight: '150px', flex: '0 0 270px', maxWidth: '320px' }}>
          <h2 style={{ fontSize: '16px', margin: 0 }}>{label} <span>({inStage.length})</span></h2>
          {inStage.map((item) => <ProspectCard key={item.id} {...{ item, changeStage, archive, restore, remove, returnTo }} />)}
          {!inStage.length && <p style={{ color: 'var(--gray-dark)' }}>No prospects in this stage.</p>}
        </section>;
      })}
    </section>}
  </main>;
}
