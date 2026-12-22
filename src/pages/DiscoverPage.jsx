import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useLocation, useSearchParams } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, MapPin, Search } from 'lucide-react';
import Button from '../components/ui/Button';
import CSVImportPanel from '../components/CSVImportPanel';
import { useDiscoveryOptions, useStartScan, useScanProgress, useCancelScan, useScanHistory, useOpportunityResults } from '../hooks/useScan';
import { humanizeIdentifier, opportunityMetricLabel, qualificationStatusLabel, regionalIndexStatusLabel, scanStatusLabel, providerLabel } from '../lib/presentation';

const ERROR_MESSAGES = {
  provider_storage_not_approved: 'Google Places is disabled because its storage and export terms are not approved.',
  provider_not_configured: 'The selected data provider is not configured.',
  provider_unsupported_category: 'This category is not supported by the selected release.',
  provider_timeout: 'The provider query exceeded its time limit. Retry with the same bounded location.',
  provider_query_interrupted: 'The provider query was interrupted.',
  provider_unavailable: 'Overture could not be reached. Retry when the public data service is available.',
  opportunity_limit_exceeded: 'Opportunity discovery supports up to 20 candidates. Choose 10 or 20 before starting.',
  provider_source_not_approved: 'The result contained a source dataset that is not approved for this workflow.',
  provider_provenance_missing: 'The provider result did not include source provenance and was rejected.',
  regional_index_disabled: 'Local regional discovery is disabled by the server configuration.',
  regional_index_missing: 'The Lahore index is missing. Complete local storage and source rights preflight before a manual refresh.',
  regional_index_expired: 'The Lahore pilot index has expired and must be removed before any new pilot is approved.',
  regional_index_shutdown: 'The Lahore pilot has been shut down and cannot be restarted under this approval.',
  regional_index_invalid: 'The Lahore index failed an integrity check and is unavailable.',
  regional_index_unsupported_location: 'The local pilot supports Lahore only.',
  regional_index_authorization_blocked: 'The owner authorization does not permit real ingestion yet.',
  regional_index_authorization_missing: 'The private owner authorization record is missing.',
  regional_index_authorization_invalid: 'The private owner authorization record could not be verified.',
  regional_index_authorization_permissions_invalid: 'The private owner authorization file permissions are too broad.',
  regional_index_host_encryption_unverified: 'Host disk encryption could not be verified. Real ingestion is blocked.',
  regional_index_host_encryption_disabled: 'Host disk encryption is off. Real ingestion is blocked.',
  regional_index_processing_failed: 'The bounded local index query stopped before completion. No incomplete result was returned.',
  regional_index_provider_unavailable: 'The pinned source could not be read. The active index was left unchanged.',
  regional_index_spill_detected: 'The local index query used disk spill and was rejected.',
  worker_queue_unavailable: 'The scan could not be queued because the worker service is unavailable.',
  worker_failed: 'The scan worker stopped unexpectedly. The failure was recorded.',
};

const fieldStyle = {
  width: '100%', height: '44px', border: 'var(--border)', background: 'var(--white)',
  fontFamily: 'var(--font-body)', fontSize: '14px', padding: '0 12px',
};

function Field({ label, icon: Icon, children, note }) {
  return <div style={{ display: 'grid', gap: '8px', minWidth: 0 }}>
    <span style={{ display: 'flex', alignItems: 'center', gap: '8px', fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold', textTransform: 'uppercase' }}>
      {Icon && <Icon size={15} />} {label}
    </span>
    {children}
    {note && <small style={{ color: 'var(--gray-mid)', lineHeight: 1.4 }}>{note}</small>}
  </div>;
}

function ProgressBar({ label, value }) {
  return <div style={{ display: 'grid', gap: '8px' }}>
    <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-ui)', fontSize: '12px', textTransform: 'uppercase' }}><span>{label}</span><span>{Math.floor(value)}%</span></div>
    <div style={{ height: '8px', background: 'var(--gray-light)', border: 'var(--border)' }}><div style={{ width: `${value}%`, height: '100%', background: 'var(--green)', transition: 'width 0.3s' }} /></div>
  </div>;
}

const RESEARCH_PRIORITIES = [
  'Ready for further research',
  'Additional evidence needed',
  'Limited research information',
  'Not relevant to selected service',
];

const FILTER_SELECT_STYLE = { ...fieldStyle, height: '40px', fontSize: '13px' };

function CandidateList({ candidates, profileId, scanId, navigate, returnTo }) {
  const [priorityFilter, setPriorityFilter] = useState('all');
  const [qualificationFilter, setQualificationFilter] = useState('all');
  const [websiteFilter, setWebsiteFilter] = useState('all');
  const [sortBy, setSortBy] = useState('priority');
  const [page, setPage] = useState(0);
  const pageSize = 10;

  const visibleCandidates = useMemo(() => {
    const filtered = candidates.filter((candidate) => {
      if (priorityFilter !== 'all' && candidate.research_priority?.label !== priorityFilter) return false;
      if (qualificationFilter !== 'all' && candidate.status !== qualificationFilter) return false;
      if (websiteFilter === 'candidate' && candidate.website?.status !== 'unverified_candidate') return false;
      if (websiteFilter === 'verified' && candidate.website?.association_status !== 'verified_official') return false;
      if (websiteFilter === 'unavailable' && candidate.website?.candidate_url) return false;
      return true;
    });
    if (sortBy === 'name') filtered.sort((a, b) => a.name.localeCompare(b.name) || a.place_id.localeCompare(b.place_id));
    else if (sortBy === 'category') filtered.sort((a, b) => (a.category || '').localeCompare(b.category || '') || a.name.localeCompare(b.name));
    else if (sortBy === 'freshness') {
      const order = { fresh: 0, stale: 1, unavailable: 2 };
      filtered.sort((a, b) => (order[a.research_priority?.evidence_freshness] ?? 3) - (order[b.research_priority?.evidence_freshness] ?? 3) || a.name.localeCompare(b.name));
    }
    return filtered;
  }, [candidates, priorityFilter, qualificationFilter, websiteFilter, sortBy]);
  const pageCount = Math.max(1, Math.ceil(visibleCandidates.length / pageSize));
  const pageCandidates = visibleCandidates.slice(page * pageSize, (page + 1) * pageSize);
  const firstVisible = visibleCandidates.length ? page * pageSize + 1 : 0;
  const lastVisible = Math.min((page + 1) * pageSize, visibleCandidates.length);

  return <>
    <fieldset style={{ margin: '12px 0', padding: '12px', border: 'var(--border)', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 190px), 1fr))', gap: '12px' }}>
      <legend>Filter and sort research candidates</legend>
      <label style={{ display: 'grid', gap: 5, fontSize: 13 }}>Research priority
        <select aria-label="Filter by research priority" value={priorityFilter} onChange={(event) => { setPriorityFilter(event.target.value); setPage(0); }} style={FILTER_SELECT_STYLE}>
          <option value="all">All priorities</option>{RESEARCH_PRIORITIES.map((label) => <option key={label} value={label}>{label}</option>)}
        </select>
      </label>
      <label style={{ display: 'grid', gap: 5, fontSize: 13 }}>Qualification
        <select aria-label="Filter by qualification" value={qualificationFilter} onChange={(event) => { setQualificationFilter(event.target.value); setPage(0); }} style={FILTER_SELECT_STYLE}>
          <option value="all">All qualification statuses</option>{['qualified', 'promising', 'research_needed', 'low_opportunity', 'outside_target', 'excluded'].map((value) => <option key={value} value={value}>{qualificationStatusLabel(value)}</option>)}
        </select>
      </label>
      <label style={{ display: 'grid', gap: 5, fontSize: 13 }}>Website evidence
        <select aria-label="Filter by website evidence" value={websiteFilter} onChange={(event) => { setWebsiteFilter(event.target.value); setPage(0); }} style={FILTER_SELECT_STYLE}>
          <option value="all">All website evidence</option><option value="candidate">Unverified candidate URL</option><option value="verified">Verified official website</option><option value="unavailable">No URL listed</option>
        </select>
      </label>
      <label style={{ display: 'grid', gap: 5, fontSize: 13 }}>Sort results
        <select aria-label="Sort research results" value={sortBy} onChange={(event) => { setSortBy(event.target.value); setPage(0); }} style={FILTER_SELECT_STYLE}>
          <option value="priority">Research priority</option><option value="freshness">Evidence freshness</option><option value="name">Business name</option><option value="category">Business category</option>
        </select>
      </label>
    </fieldset>
    <p role="status">Showing {firstVisible}–{lastVisible} of {visibleCandidates.length} matching research candidates ({candidates.length} total). Research priority does not indicate qualification, demand, or buying intent.</p>
    {visibleCandidates.length === 0 && <p role="status">No candidates match these filters. Change one or more filters to view the available results.</p>}
    {pageCandidates.map((candidate) => <article key={candidate.place_id} style={{ borderTop: '1px solid var(--gray-light)', padding: '16px 0', display: 'grid', gap: 8 }}>
      <h3 style={{ margin: 0 }}>{candidate.name} <small style={{ fontWeight: 400 }}>· {candidate.city}</small></h3>
      <p style={{ margin: 0 }}><strong>Research priority: {candidate.research_priority?.label || 'Limited research information'}</strong> · Qualification: {qualificationStatusLabel(candidate.status)}</p>
      <p style={{ margin: 0 }}>{candidate.research_priority?.reason || candidate.selected_why}</p>
      <p style={{ margin: 0 }}><strong>Service:</strong> {humanizeIdentifier(candidate.service)} · <strong>Category:</strong> {humanizeIdentifier(candidate.category || 'unknown')} · <strong>Website:</strong> {humanizeIdentifier(candidate.website.status)} · <strong>Website review:</strong> {humanizeIdentifier(candidate.audit.status)}</p>
      <div>
        <strong>Available evidence</strong>
        <ul>{(candidate.research_priority?.available_evidence || []).map((item) => <li key={item}>{item}</li>)}</ul>
        {!candidate.research_priority?.available_evidence?.length && <p>No current evidence has been recorded.</p>}
      </div>
      <div>
        <strong>Still unknown</strong>
        {(candidate.research_priority?.missing_information || []).length
          ? <ul>{candidate.research_priority.missing_information.map((item) => <li key={item}>{item}</li>)}</ul>
          : <p>No additional research gaps are recorded in this summary.</p>}
      </div>
      {(candidate.research_priority?.contradictions || []).length > 0 && <div><strong>Conflicting evidence</strong><ul>{candidate.research_priority.contradictions.map((item) => <li key={item}>{item}</li>)}</ul></div>}
      <p style={{ margin: 0 }}><strong>Qualification assessment:</strong> {candidate.evidence_reason || 'The existing qualification rules have not established a service opportunity.'}</p>
      <small>{candidate.research_priority?.qualification_note}</small>
      <p style={{ margin: 0 }}><strong>Suggested next research action:</strong> {candidate.next_research_action || candidate.research_priority?.next_action}</p>
      {candidate.research_priority?.audit_failure_explanation && <p role="status" style={{ margin: 0 }}>{candidate.research_priority.audit_failure_explanation}</p>}
      <small style={{ color: 'var(--gray-mid)' }}>Source: {providerLabel(candidate.provenance.provider)} · release {candidate.provenance.release} · {candidate.provenance.attribution || candidate.provenance.license_id}</small>
      <div><Button variant="ghost" onClick={() => navigate(`/leads/${candidate.place_id}?profile_id=${profileId}&scan_id=${scanId}`, { state: { returnTo } })}>REVIEW CANDIDATE</Button></div>
    </article>)}
    {visibleCandidates.length > pageSize && <nav aria-label="Research result pages" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 12, padding: '12px 0' }}>
      <Button variant="outline" onClick={() => setPage((current) => Math.max(0, current - 1))} disabled={page === 0}>Previous results</Button>
      <span aria-live="polite">Page {page + 1} of {pageCount}</span>
      <Button variant="outline" onClick={() => setPage((current) => Math.min(pageCount - 1, current + 1))} disabled={page >= pageCount - 1}>Next results</Button>
    </nav>}
  </>;
}

export default function DiscoverPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const [scanId, setScanId] = useState(searchParams.get('scan_id'));
  const [provider, setProvider] = useState('overture_places');
  const [category, setCategory] = useState('');
  const [locationId, setLocationId] = useState('');
  const [maxResults, setMaxResults] = useState(20);
  const [opportunityMode, setOpportunityMode] = useState(false);
  const [service, setService] = useState('');
  const [targetCategories, setTargetCategories] = useState([]);
  const [indicators, setIndicators] = useState([]);
  const [channels, setChannels] = useState([]);
  const optionsQuery = useDiscoveryOptions();
  const options = optionsQuery.data;
  const scansQuery = useScanHistory();
  const startScan = useStartScan();
  const cancelScan = useCancelScan();
  const { data: scan, error: scanError, isError: isScanError } = useScanProgress(scanId);
  const opportunityQuery = useOpportunityResults(scanId, scan?.status === 'completed' && Boolean(scan?.opportunity_intent));
  const categories = options?.categories || [];
  const locations = options?.locations || [];
  const availableLocations = provider === 'overture_places' && !options?.fixture_enabled
    ? locations.filter((item) => item.id === 'lahore_pk')
    : locations;
  const selectedLocation = availableLocations.find((item) => item.id === locationId);
  const resultLimitOptions = [10, 20, 40, options?.maximum_results || 60]
    .filter((value, index, all) => all.indexOf(value) === index && value <= (options?.maximum_results || 60));
  const opportunityLimitValid = !opportunityMode || Number(maxResults) <= 20;

  useEffect(() => {
    setScanId(searchParams.get('scan_id'));
  }, [searchParams]);

  const active = Boolean(startScan.isPending || (scan && ['pending', 'gathering', 'enriching', 'scoring'].includes(scan.status)));
  const status = startScan.isError || isScanError ? 'failed' : scan?.status;
  const rawError = startScan.error?.response?.data?.detail || scan?.error_code || scanError?.response?.data?.detail;
  const errorCode = typeof rawError === 'string' ? rawError : rawError?.code;
  const errorMessage = ERROR_MESSAGES[errorCode] || (status === 'failed' ? 'The scan failed. Check the provider status and retry.' : '');
  const total = scan?.total_places || 0;
  const maximum = Math.max(scan?.max_results || Number(maxResults) || 1, 1);
  const foundProgress = scan?.status === 'completed' ? 100 : Math.min(100, total / maximum * 100);
  const enrichProgress = scan?.status === 'scoring' || scan?.status === 'completed' ? 100 : total ? Math.min(100, (scan?.enriched_count || 0) / total * 100) : 0;
  const scoreProgress = scan?.status === 'completed' ? 100 : total ? Math.min(100, (scan?.scored_count || 0) / total * 100) : 0;
  const regionalIndexRun = scan?.provider_metadata?.discovery_source === 'local_regional_index';
  const regionalIndex = options?.regional_index;

  const handleStart = async (useMockData = false) => {
    if ((!category && !(opportunityMode && targetCategories.length)) || !selectedLocation ||
        (opportunityMode && (!service || !opportunityLimitValid))) return;
    setScanId(null);
    startScan.reset();
    try {
      const result = await startScan.mutateAsync({
        niche: opportunityMode
          ? targetCategories.map((id) => categories.find((item) => item.id === id)?.label || id).join(', ')
          : categories.find((item) => item.id === category)?.label || category,
        city: selectedLocation.city,
        maxResults: Number(maxResults),
        provider,
        category,
        locationId,
        useMockData,
        opportunity: opportunityMode ? { service, categories: targetCategories, indicators, preferred_channels: channels } : null,
      });
      setScanId(result.id);
      setSearchParams({ scan_id: result.id }, { replace: true });
    } catch { /* The persisted request error is displayed below. */ }
  };

  const reset = () => {
    setScanId(null);
    setSearchParams({}, { replace: true });
    startScan.reset();
  };

  return <div style={{ display: 'flex', flexDirection: 'column', gap: '32px', maxWidth: '900px', margin: '0 auto', paddingTop: '36px' }}>
    <header style={{ textAlign: 'center' }}>
      <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '42px', fontWeight: 800, textTransform: 'uppercase', margin: 0, lineHeight: 1.05 }}>BUSINESS DISCOVERY</h1>
      <p style={{ color: 'var(--gray-dark)', fontFamily: 'var(--font-body)' }}>Search the pinned Overture Places release for real businesses in supported locations.</p>
    </header>

    {!scanId && <>
      <section style={{ display: 'grid', gap: '20px', background: 'var(--white)', border: 'var(--border)', padding: '24px' }}>
        {optionsQuery.isError && <p role="alert" style={{ color: 'var(--red)' }}>Discovery options could not be loaded. Retry the page.</p>}
        {regionalIndex && regionalIndex.status !== 'ready' && <aside role="status" style={{ border: 'var(--border)', padding: '12px', background: 'var(--gray-light)' }}>
          <strong>Local Overture index unavailable: {regionalIndexStatusLabel(regionalIndex.status)}.</strong>
          <p style={{ margin: '6px 0 0' }}>Lahore discovery stays disabled until the local host storage, owner authorization, and pinned index checks pass. No remote search fallback is used.</p>
        </aside>}
        <label style={{ display: 'flex', alignItems: 'center', gap: 10 }}><input type="checkbox" checked={opportunityMode} onChange={(event) => setOpportunityMode(event.target.checked)} /> Find research candidates for a service I offer</label>
        {opportunityMode && <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
          <Field label="SERVICE YOU OFFER"><select aria-label="Service you offer" value={service} onChange={(event) => setService(event.target.value)} style={fieldStyle}><option value="">Select a service…</option>{(options?.services || []).map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></Field>
          <Field label="TARGET CATEGORIES (UP TO 3)"><select aria-label="Add target category" value="" onChange={(event) => { const value = event.target.value; if (value && targetCategories.length < 3 && !targetCategories.includes(value)) setTargetCategories([...targetCategories, value]); }} style={fieldStyle}><option value="">Add a category…</option>{categories.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select><small>{targetCategories.map((id) => categories.find((item) => item.id === id)?.label || id).join(', ') || 'Select at least one category'}</small><button type="button" onClick={() => setTargetCategories([])}>Clear categories</button></Field>
          <Field label="RESEARCH INDICATORS"><div style={{ display: 'grid', gap: 5 }}>{(options?.opportunity_indicators || []).map((item) => <label key={item.id}><input type="checkbox" checked={indicators.includes(item.id)} onChange={(event) => setIndicators(event.target.checked ? [...indicators, item.id] : indicators.filter((value) => value !== item.id))} /> {item.label}</label>)}<small>Saved as research hints only. They do not filter providers or determine qualification.</small></div></Field>
          <Field label="CONTACT CHANNEL PRIORITY PREFERENCE"><div style={{ display: 'grid', gap: 5 }}>{(options?.contact_channels || []).map((item) => <label key={item.id}><input type="checkbox" checked={channels.includes(item.id)} onChange={(event) => setChannels(event.target.checked ? [...channels, item.id] : channels.filter((value) => value !== item.id))} /> {item.label}</label>)}<small>Does not filter results or establish outreach consent; it affects preference only when a channel is observed.</small></div></Field>
        </div>}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
          <Field label="DATA SOURCE">
            <select aria-label="Data source" value={provider} onChange={(event) => setProvider(event.target.value)} style={fieldStyle}>
              {(options?.providers || []).map((item) => <option key={item.id} value={item.id} disabled={!item.enabled}>{item.label}{!item.enabled ? ' — disabled' : ''}</option>)}
            </select>
            <small style={{ color: 'var(--gray-mid)' }}>Google Places is disabled for storage, analysis and export.</small>
          </Field>
          <Field label="MAXIMUM RESULTS">
            <select aria-label="Maximum results" value={maxResults} onChange={(event) => setMaxResults(Number(event.target.value))} style={fieldStyle}>
              {resultLimitOptions.map((value) => <option key={value} value={value} disabled={opportunityMode && value > 20}>{value}{opportunityMode && value > 20 ? ' — unavailable for service research' : ''}</option>)}
            </select>
            {opportunityMode && <small>Service research accepts 10 or 20 candidates. If a larger limit was previously selected, change it before starting.</small>}
          </Field>
          <Field label="BUSINESS CATEGORY" icon={Search}>
            <select aria-label="Business category" value={category} onChange={(event) => setCategory(event.target.value)} style={fieldStyle}>
              <option value="">Select a supported category…</option>
              {categories.map((item) => <option value={item.id} key={item.id}>{item.label}</option>)}
            </select>
          </Field>
          <Field label="SUPPORTED LOCATION" icon={MapPin} note={selectedLocation?.accuracy_note}>
            <select aria-label="Supported location" value={locationId} onChange={(event) => setLocationId(event.target.value)} style={fieldStyle}>
              <option value="">Select city and country…</option>
              {availableLocations.map((item) => <option value={item.id} key={item.id}>{item.city}, {item.region}, {item.country}</option>)}
            </select>
          </Field>
        </div>
        {options && <p style={{ margin: 0, color: 'var(--gray-mid)', fontSize: '12px' }}>Pinned release: {options.release}. Overture confidence is source confidence, not sales-opportunity confidence.</p>}
        <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
          <Button variant="primary" onClick={() => handleStart(false)} disabled={(!category && !(opportunityMode && targetCategories.length)) || !locationId || (opportunityMode && (!service || !opportunityLimitValid)) || !options?.providers?.find((item) => item.id === provider)?.enabled || startScan.isPending} style={{ flex: 1, minWidth: '220px', height: '52px' }}>
            {startScan.isPending ? 'STARTING SCAN…' : 'START OVERTURE SCAN →'}
          </Button>
          {options?.fixture_enabled && <Button variant="outline" onClick={() => handleStart(true)} disabled={(!category && !(opportunityMode && targetCategories.length)) || !locationId || (opportunityMode && (!service || !opportunityLimitValid)) || startScan.isPending} style={{ height: '52px' }}>RUN LOCAL FIXTURE</Button>}
        </div>
      </section>
      <CSVImportPanel />
      <section style={{ background: 'var(--white)', border: 'var(--border)', padding: '24px' }}>
        <h2 style={{ marginTop: 0, fontFamily: 'var(--font-ui)', fontSize: '14px', textTransform: 'uppercase' }}>RECENT SCANS</h2>
        {scansQuery.isError && <p role="alert">Scan history is unavailable.</p>}
        {!scansQuery.isError && (scansQuery.data || []).length === 0 && <p style={{ color: 'var(--gray-mid)' }}>No scans yet.</p>}
        {(scansQuery.data || []).map((item) => <div key={item.id} style={{ display: 'flex', justifyContent: 'space-between', gap: '16px', borderTop: '1px solid var(--gray-light)', padding: '10px 0', fontFamily: 'var(--font-body)', fontSize: '13px' }}>
          <span>{item.category || item.query} · {item.city} · {providerLabel(item.provider)}</span>
          <button type="button" onClick={() => { setScanId(item.id); setSearchParams({ scan_id: item.id }, { replace: true }); }} style={{ border: 0, background: 'none', textDecoration: 'underline', cursor: 'pointer' }}>View {scanStatusLabel(item.status).toLocaleLowerCase()}</button>
        </div>)}
      </section>
    </>}

    {scanId && <section aria-live="polite" style={{ display: 'grid', gap: '20px', background: 'var(--white)', border: status === 'failed' ? '2px solid var(--red)' : 'var(--border)', padding: '28px' }}>
      {scan?.mode === 'fixture' && <strong style={{ color: 'var(--red)', textAlign: 'center' }}>LOCAL FIXTURE DATA · NOT LIVE BUSINESS DATA</strong>}
      {status === 'failed' ? <div style={{ textAlign: 'center' }}><AlertTriangle size={44} color="var(--red)" /><h2 style={{ color: 'var(--red)' }}>SCAN FAILED</h2><p role="alert">{errorMessage}</p></div> : null}
      {status === 'cancelled' && <div><h2>SCAN CANCELLED</h2><p>{total} businesses were persisted before cancellation.</p></div>}
      {!['failed', 'cancelled'].includes(status) && <>
        <ProgressBar label="1 · BUSINESSES FOUND" value={foundProgress} />
        {regionalIndexRun
          ? <p style={{ margin: 0, textAlign: 'center' }}>Website checks were not run. Provider URLs remain unverified candidates.</p>
          : <ProgressBar label="2 · WEBSITES INSPECTED" value={enrichProgress} />}
        <ProgressBar label="3 · SCORING" value={scoreProgress} />
        <p style={{ textAlign: 'center', margin: 0 }}>{total} discovered · {regionalIndexRun ? 'website checks not run' : `${scan?.enriched_count || 0} inspected`} · {scan?.scored_count || 0} scored</p>
        {scan?.error_code && <p role="status" style={{ textAlign: 'center' }}>{ERROR_MESSAGES[scan.error_code] || 'The scan stopped before all steps were complete.'} Partial results remain available.</p>}
        {scan?.provider_metadata && <small style={{ color: 'var(--gray-mid)', textAlign: 'center' }}>Release {scan.provider_metadata.release} · {scan.provider_metadata.query_seconds}s · {scan.provider_metadata.duplicates_removed} duplicates removed</small>}
        {scan?.status === 'completed' && <div style={{ display: 'flex', justifyContent: 'center', gap: '12px', flexWrap: 'wrap' }}>
          <CheckCircle2 color="var(--green)" /><strong>SCAN COMPLETE · {total} businesses</strong>
          <Button onClick={() => navigate(`/leads?scan_id=${scanId}`)}>VIEW LEADS →</Button>
        </div>}
        {scan?.opportunity_intent && scan?.status === 'completed' && <section aria-label="Opportunity candidate results" style={{ borderTop: '1px solid var(--gray-light)', paddingTop: 18 }}>
          <h2>Service research results</h2><p>Research candidates are ordered by evidence availability and service relevance. They are not confirmed opportunities.</p>{opportunityQuery.isLoading && <p role="status">Loading qualification and research evidence…</p>}{opportunityQuery.isError && <p role="alert">Results could not be loaded. Previously saved leads remain available.</p>}
          {opportunityQuery.data && <><p>{Object.entries(opportunityQuery.data.summary).filter(([key]) => ['discovered_records','qualified_prospects','promising_candidates','research_needed','low_opportunity','failed_or_restricted_audits'].includes(key)).map(([key,value]) => `${opportunityMetricLabel(key)}: ${value}`).join(' · ')}</p>
            <CandidateList candidates={opportunityQuery.data.candidates} profileId={opportunityQuery.data.profile_id} scanId={scanId} navigate={navigate} returnTo={`${location.pathname}${location.search}`} /></>}
        </section>}
        {active && <Button variant="ghost" onClick={() => cancelScan.mutate(scanId)} disabled={cancelScan.isPending || scan?.cancel_requested}>{scan?.cancel_requested ? 'CANCELLATION REQUESTED…' : 'CANCEL SCAN'}</Button>}
      </>}
      {(status === 'failed' || status === 'cancelled' || status === 'completed') && <div style={{ display: 'flex', justifyContent: 'center', gap: '12px' }}>
        {status === 'failed' && <Button variant="outline" onClick={() => handleStart(false)}>RETRY</Button>}
        <Button variant="ghost" onClick={reset}>BACK TO DISCOVERY</Button>
      </div>}
    </section>}
  </div>;
}
