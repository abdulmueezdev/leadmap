import React, { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';
import { humanizeIdentifier } from '../lib/presentation';
import Button from './ui/Button';
import Input from './ui/Input';
import { useProspectByPlace, useUpdateProspect } from '../hooks/useProspects';

const SERVICE_IDS = [
  'new_website_development', 'website_redesign', 'mobile_optimization',
  'website_performance_optimization', 'technical_seo', 'booking_system_integration',
  'contact_inquiry_improvements', 'online_ordering', 'website_maintenance',
];
const TABS = [
  ['research', 'Research'], ['plans', 'Project plans'], ['proposals', 'Proposals'],
];
const boxStyle = { display: 'grid', gap: '12px', padding: '16px', background: 'var(--white)', border: 'var(--border)', minWidth: 0 };
const fieldStyle = { display: 'grid', gap: '5px', fontFamily: 'var(--font-ui)', fontSize: '13px', minWidth: 0 };
const inputStyle = { width: '100%', maxWidth: '100%', boxSizing: 'border-box' };
const buttonRow = { display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' };
const emptyPricing = () => ({ currency: 'PKR', items: [], discount: { mode: 'none', value: '0' }, tax: { mode: 'none', value: '0' }, payment_milestones: [] });
const emptyProposalContent = () => ({ client_overview: '', objectives: [], assumptions: [], questions_for_confirmation: [], scope: [], deliverables: [], timeline: [], exclusions: [], next_steps: [] });
const splitLines = (value) => value.split('\n').map((line) => line.trim()).filter(Boolean);
const listLines = (value) => (value || []).join('\n');
const toMilestoneLines = (value) => (value || []).map((item) => [item.title, item.description, item.duration].join(' | ')).join('\n');
const fromMilestoneLines = (value) => splitLines(value).map((line) => {
  const [title, description = '', duration = ''] = line.split('|').map((part) => part.trim());
  return { title, description, duration };
});
const toEstimateLines = (value) => (value || []).map((item) => [item.title, item.hours, item.note || ''].join(' | ')).join('\n');
const fromEstimateLines = (value) => splitLines(value).map((line) => {
  const [title, hours = '', note = ''] = line.split('|').map((part) => part.trim());
  return { title, hours, note };
});
const toPaymentLines = (value) => (value || []).map((item) => [item.label, item.percent, item.due_description || ''].join(' | ')).join('\n');
const fromPaymentLines = (value) => splitLines(value).map((line) => {
  const [label, percent = '', due_description = ''] = line.split('|').map((part) => part.trim());
  return { label, percent, due_description };
});
const formatMoney = (minor, currency) => {
  if (minor == null) return 'Not priced';
  try {
    return new Intl.NumberFormat(undefined, { style: 'currency', currency }).format(minor / 100);
  } catch {
    return `${currency} ${(minor / 100).toFixed(2)}`;
  }
};

const TextList = ({ label, value, onChange, rows = 3, hint }) => <label style={fieldStyle}>
  {label}
  {hint && <small>{hint}</small>}
  <textarea aria-label={label} style={inputStyle} value={listLines(value)} rows={rows} onChange={(event) => onChange(splitLines(event.target.value))} />
</label>;

const TextField = ({ label, value, onChange, maxLength = 3000, rows = 3, hint }) => <label style={fieldStyle}>
  {label}
  {hint && <small>{hint}</small>}
  {rows === 1 ? <Input aria-label={label} style={inputStyle} maxLength={maxLength} value={value || ''} onChange={(event) => onChange(event.target.value)} />
    : <textarea aria-label={label} style={inputStyle} maxLength={maxLength} rows={rows} value={value || ''} onChange={(event) => onChange(event.target.value)} />}
</label>;

export default function CommercialWorkspacePanel({ lead }) {
  const queryClient = useQueryClient();
  const prospectLookup = useProspectByPlace(lead.id);
  const prospect = prospectLookup.data;
  const updateProspect = useUpdateProspect();
  const [tab, setTab] = useState('research');
  const [selected, setSelected] = useState([]);
  const [dismissed, setDismissed] = useState([]);
  const [considerations, setConsiderations] = useState('');
  const [preferencesDirty, setPreferencesDirty] = useState(false);
  const [planId, setPlanId] = useState('');
  const [planTitle, setPlanTitle] = useState('');
  const [planContent, setPlanContent] = useState(null);
  const [planBaseline, setPlanBaseline] = useState('');
  const [proposalId, setProposalId] = useState('');
  const [proposalTitle, setProposalTitle] = useState('');
  const [proposalStatus, setProposalStatus] = useState('draft');
  const [proposalPlanId, setProposalPlanId] = useState('');
  const [proposalContent, setProposalContent] = useState(emptyProposalContent());
  const [pricing, setPricing] = useState(emptyPricing());
  const [proposalBaseline, setProposalBaseline] = useState('');
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [showPreview, setShowPreview] = useState(false);
  const [showRevisions, setShowRevisions] = useState(false);

  const research = useQuery({
    queryKey: ['commercial-research', prospect?.id],
    queryFn: async () => (await api.get(`/v1/prospects/${prospect.id}/commercial-research`)).data.data,
    enabled: Boolean(prospect?.id), retry: 0,
  });
  const plans = useQuery({
    queryKey: ['commercial-plans', prospect?.id],
    queryFn: async () => (await api.get(`/v1/prospects/${prospect.id}/project-plans`)).data.data || [],
    enabled: Boolean(prospect?.id), retry: 0,
  });
  const proposals = useQuery({
    queryKey: ['commercial-proposals', prospect?.id],
    queryFn: async () => (await api.get(`/v1/prospects/${prospect.id}/proposals`)).data.data || [],
    enabled: Boolean(prospect?.id), retry: 0,
  });
  const revisions = useQuery({
    queryKey: ['commercial-revisions', proposalId],
    queryFn: async () => (await api.get(`/v1/proposals/${proposalId}/revisions`)).data.data || [],
    enabled: Boolean(proposalId && showRevisions), retry: 0,
  });
  const pricingPreview = useQuery({
    queryKey: ['commercial-pricing-preview', JSON.stringify(pricing)],
    queryFn: async () => (await api.post('/v1/commercial/pricing-preview', pricing)).data.data,
    enabled: pricing.items.length > 0, retry: 0,
  });
  const plan = useMemo(() => plans.data?.find((item) => item.id === planId) || null, [plans.data, planId]);
  const proposal = useMemo(() => proposals.data?.find((item) => item.id === proposalId) || null, [proposals.data, proposalId]);
  const currentPlanForm = planContent ? { title: planTitle, content: planContent } : null;
  const planDirty = Boolean(currentPlanForm && planBaseline
    && planBaseline !== JSON.stringify(currentPlanForm));
  const currentProposalForm = { title: proposalTitle, status: proposalStatus, project_plan_id: proposalPlanId || null,
    content: proposalContent, pricing };
  const proposalDirty = Boolean(proposalId ? proposalBaseline && proposalBaseline !== JSON.stringify(currentProposalForm)
    : JSON.stringify(currentProposalForm) !== JSON.stringify({ title: '', status: 'draft', project_plan_id: null,
      content: emptyProposalContent(), pricing: emptyPricing() }));
  const hasUnsaved = preferencesDirty || planDirty || proposalDirty;

  useEffect(() => {
    if (!prospect || preferencesDirty) return;
    setSelected(prospect.service_interests || []);
    setDismissed(prospect.dismissed_suggestions || []);
    setConsiderations(prospect.project_considerations || '');
  }, [prospect, preferencesDirty]);

  useEffect(() => {
    if (!plan || planDirty) return;
    setPlanTitle(plan.title);
    setPlanContent(plan.content);
    setPlanBaseline(JSON.stringify({ title: plan.title, content: plan.content }));
  }, [plan, planDirty]);

  useEffect(() => {
    if (!proposal || proposalDirty) return;
    setProposalTitle(proposal.title);
    setProposalStatus(proposal.status);
    setProposalPlanId(proposal.project_plan_id || '');
    setProposalContent(proposal.content || emptyProposalContent());
    setPricing(proposal.pricing || emptyPricing());
    setProposalBaseline(JSON.stringify({ title: proposal.title, status: proposal.status,
      project_plan_id: proposal.project_plan_id || null, content: proposal.content || emptyProposalContent(),
      pricing: proposal.pricing || emptyPricing() }));
  }, [proposal, proposalDirty]);

  useEffect(() => {
    if (!hasUnsaved) return undefined;
    const warn = (event) => { event.preventDefault(); event.returnValue = ''; };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [hasUnsaved]);

  const invalidate = async () => Promise.all([
    queryClient.invalidateQueries({ queryKey: ['commercial-research', prospect?.id] }),
    queryClient.invalidateQueries({ queryKey: ['commercial-plans', prospect?.id] }),
    queryClient.invalidateQueries({ queryKey: ['commercial-proposals', prospect?.id] }),
    queryClient.invalidateQueries({ queryKey: ['commercial-revisions', proposalId] }),
    queryClient.invalidateQueries({ queryKey: ['prospect', prospect?.id] }),
    queryClient.invalidateQueries({ queryKey: ['prospect-by-place', lead.id] }),
  ]);
  const createPlan = useMutation({
    mutationFn: async ({ title, selected_services }) => (await api.post(`/v1/prospects/${prospect.id}/project-plans`, { title, selected_services })).data.data,
    onSuccess: async (created) => { await invalidate(); setPlanId(created.id); setPlanTitle(created.title); setPlanContent(created.content); setPlanBaseline(JSON.stringify({ title: created.title, content: created.content })); setError(''); setMessage('A project planning template was created. It is an editable starting point.'); },
    onError: () => setError('The project plan was not created. Existing plans are unchanged.'),
  });
  const savePlan = useMutation({
    mutationFn: async () => (await api.patch(`/v1/project-plans/${plan.id}`, { version: plan.version, title: planTitle, content: planContent })).data.data,
    onSuccess: async (saved) => { setPlanId(saved.id); setPlanTitle(saved.title); setPlanContent(saved.content); setPlanBaseline(JSON.stringify({ title: saved.title, content: saved.content })); await invalidate(); setError(''); setMessage('Project plan saved.'); },
    onError: () => setError('The project plan was not saved. Refresh it and retry; the saved version is unchanged.'),
  });
  const createProposal = useMutation({
    mutationFn: async () => (await api.post(`/v1/prospects/${prospect.id}/proposals`, {
      title: proposalTitle.trim() || 'Proposal draft', project_plan_id: proposalPlanId || null,
      status: proposalStatus, content: proposalContent, pricing,
    })).data.data,
    onSuccess: async (created) => { await invalidate(); setProposalId(created.id); setProposalTitle(created.title); setProposalStatus(created.status); setProposalPlanId(created.project_plan_id || ''); setProposalContent(created.content); setPricing(created.pricing); setProposalBaseline(JSON.stringify({ title: created.title, status: created.status, project_plan_id: created.project_plan_id || null, content: created.content, pricing: created.pricing })); setError(''); setMessage('Proposal draft saved locally. Nothing was sent or published.'); },
    onError: () => setError('The proposal draft was not saved. Check the fields and try again.'),
  });
  const saveProposal = useMutation({
    mutationFn: async () => (await api.patch(`/v1/proposals/${proposal.id}`, {
      version: proposal.version, title: proposalTitle, status: proposalStatus,
      project_plan_id: proposalPlanId || null, content: proposalContent, pricing,
    })).data.data,
    onSuccess: async (saved) => { await invalidate(); setProposalTitle(saved.title); setProposalStatus(saved.status); setProposalPlanId(saved.project_plan_id || ''); setProposalContent(saved.content); setPricing(saved.pricing); setProposalBaseline(JSON.stringify({ title: saved.title, status: saved.status, project_plan_id: saved.project_plan_id || null, content: saved.content, pricing: saved.pricing })); setError(''); setMessage('Proposal revision saved.'); },
    onError: () => setError('The proposal was not saved. Refresh and compare the current version before retrying.'),
  });
  const duplicateProposal = useMutation({
    mutationFn: async () => (await api.post(`/v1/proposals/${proposal.id}/duplicate`)).data.data,
    onSuccess: async (created) => { await invalidate(); setProposalId(created.id); setProposalTitle(created.title); setProposalStatus('draft'); setProposalPlanId(created.project_plan_id || ''); setProposalContent(created.content); setPricing(created.pricing); setProposalBaseline(JSON.stringify({ title: created.title, status: 'draft', project_plan_id: created.project_plan_id || null, content: created.content, pricing: created.pricing })); setError(''); setMessage('A separate draft copy was created locally. Nothing was sent or published.'); },
    onError: () => setError('The proposal could not be copied. The original remains unchanged.'),
  });

  if (lead.suppressed) return null;
  if (prospectLookup.isLoading) return <section style={boxStyle} aria-label="Commercial workspace"><p role="status">Loading the prospect record…</p></section>;
  if (prospectLookup.isError) return <section style={boxStyle} aria-label="Commercial workspace"><h2>Commercial research and proposals</h2><p role="alert">Prospect status is unavailable. Refresh the page before editing.</p></section>;
  if (!prospect) return <section style={boxStyle} aria-label="Commercial workspace"><h2 style={{ margin: 0 }}>Commercial research and proposals</h2><p>Save this business as a prospect before preparing research plans or drafts.</p></section>;

  const confirmDiscard = () => !hasUnsaved || window.confirm('Discard unsaved changes in the commercial workspace?');
  const switchTab = (nextTab) => { if (!confirmDiscard()) return; setError(''); setMessage(''); setTab(nextTab); };
  const choosePlan = (nextId) => {
    if (!confirmDiscard()) return;
    setPlanId(nextId);
    setPlanTitle('');
    setPlanContent(null);
    setPlanBaseline('');
  };
  const chooseProposal = (nextId) => {
    if (!confirmDiscard()) return;
    setProposalId(nextId);
    setProposalTitle('');
    setProposalStatus('draft');
    setProposalPlanId('');
    setProposalContent(emptyProposalContent());
    setPricing(emptyPricing());
    setProposalBaseline('');
    setShowPreview(false);
    setShowRevisions(false);
  };
  const updatePlanContent = (field, value) => setPlanContent((old) => ({ ...old, [field]: value }));
  const updateProposalContent = (field, value) => setProposalContent((old) => ({ ...old, [field]: value }));
  const savePreferences = async () => {
    setError(''); setMessage('');
    try {
      const saved = await updateProspect.mutateAsync({ id: prospect.id, patch: {
        version: prospect.version, service_interests: selected, dismissed_suggestions: dismissed,
        project_considerations: considerations,
      } });
      setSelected(saved.service_interests || []); setDismissed(saved.dismissed_suggestions || []);
      setConsiderations(saved.project_considerations || ''); setPreferencesDirty(false); setMessage('Your research choices and project considerations were saved.');
    } catch {
      setError('Your research choices were not saved. The previous saved values remain in place.');
    }
  };
  const savePlanClick = () => savePlan.mutate();
  const saveProposalClick = () => proposal ? saveProposal.mutate() : createProposal.mutate();
  const pending = createPlan.isPending || savePlan.isPending || createProposal.isPending || saveProposal.isPending || duplicateProposal.isPending || updateProspect.isPending;
  const currentTotals = pricingPreview.data || (proposalDirty ? null : proposal?.totals) || null;

  return <section style={{ ...boxStyle, marginTop: '12px' }} aria-label="Commercial workspace">
    <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '12px', flexWrap: 'wrap' }}>
      <div><h2 style={{ margin: 0 }}>Commercial research and proposals</h2><p style={{ margin: '4px 0 0' }}>Evidence can suggest a service to investigate. It does not prove demand, need or buying intent.</p></div>
      <div style={buttonRow}><span>{hasUnsaved ? 'Unsaved changes' : 'Saved locally'}</span></div>
    </header>
    <nav aria-label="Commercial workspace sections" style={buttonRow}>
      {TABS.map(([id, label]) => <Button key={id} type="button" variant={tab === id ? 'primary' : 'outline'} aria-pressed={tab === id} onClick={() => switchTab(id)}>{label}</Button>)}
    </nav>
    {error && <p role="alert">{error}</p>}{message && <p role="status">{message}</p>}

    {tab === 'research' && <section aria-label="Commercial research" style={{ display: 'grid', gap: '14px' }}>
      {research.isLoading && <p role="status">Loading current evidence and recommendations…</p>}
      {research.isError && <p role="alert">Current research is unavailable. Try again before using observations in a draft.</p>}
      {research.data && <>
        <div style={boxStyle}>
          <h3 style={{ margin: 0 }}>Business overview</h3>
          <p style={{ margin: 0 }}>{research.data.business.name} · {research.data.business.city || 'City not recorded'} · {humanizeIdentifier(research.data.business.category, 'Category not recorded')}</p>
          <p style={{ margin: 0 }}>Website association: {humanizeIdentifier(research.data.business.website_association_status)} · Evidence: {humanizeIdentifier(research.data.evidence_state)}</p>
          <p style={{ margin: 0 }}>Your research priority: {humanizeIdentifier(research.data.prospect.priority)} · Qualification remains a separate evidence-based assessment.</p>
          {research.data.business.attribution && <small>Source attribution: {research.data.business.attribution}</small>}
          {research.data.proposal_readiness && <p style={{ margin: 0 }}><strong>Draft readiness:</strong> {research.data.proposal_readiness}. User-entered overview text remains unverified.</p>}
        </div>
        <fieldset style={{ border: '1px solid var(--gray-light)', padding: '14px', display: 'grid', gap: '10px' }}>
          <legend>Services you are choosing to research</legend>
          {research.data.service_catalog.map((service) => <label key={service.id} style={{ display: 'flex', gap: '8px', alignItems: 'flex-start' }}>
            <input type="checkbox" checked={selected.includes(service.id)} onChange={(event) => {
              setSelected(event.target.checked ? [...selected, service.id] : selected.filter((item) => item !== service.id));
              setPreferencesDirty(true);
            }} />
            <span>{service.name} <small>· Your selection; separate from automated suggestions</small></span>
          </label>)}
        </fieldset>
        <TextField label="Your project considerations" value={considerations} onChange={(value) => { setConsiderations(value); setPreferencesDirty(true); }} maxLength={2000} hint="Your notes are planning context, not independent evidence." />
        <div style={buttonRow}><Button type="button" onClick={savePreferences} disabled={!preferencesDirty || pending}>SAVE RESEARCH CHOICES</Button></div>
        {research.data.verified_observations.length > 0 && <section style={boxStyle} aria-label="Current verified observations">
          <h3 style={{ margin: 0 }}>Current verified observations</h3>
          <p>These scoped website observations are separate from qualification and buying intent.</p>
          <ul>{research.data.verified_observations.map((item) => <li key={item.id}>
            {item.observation} <small>· {item.source} · {item.observed_at ? new Date(item.observed_at).toLocaleDateString() : 'Date unavailable'} · {humanizeIdentifier(item.evidence_quality)}</small>
            {item.source_url && <div><a href={item.source_url} target="_blank" rel="noreferrer">Open inspected source</a></div>}
            {item.scope_limitations && <small>{item.scope_limitations}</small>}
          </li>)}</ul>
        </section>}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(280px, 100%), 1fr))', gap: '12px' }}>
          {research.data.recommendations.map((item) => <article key={item.service} style={boxStyle}>
            <header><h3 style={{ margin: 0 }}>{item.service_name}</h3><strong>{item.state_label}</strong><p>{item.rationale}</p></header>
            <p style={{ margin: 0 }}><strong>Relevance:</strong> {item.relevance === 'category_relevant' ? 'Category is relevant to investigate' : item.relevance === 'category_not_matched' ? 'Category is not a current match' : item.relevance === 'not_assessed' ? 'General service' : 'Not assessed'} · {item.relevance_note}</p>
            <p style={{ margin: 0 }}><strong>Existing qualification:</strong> {humanizeIdentifier(item.qualification_status)}</p>
            {item.observations.length > 0 && <div><strong>Supporting observations</strong><ul>{item.observations.map((observation) => <li key={observation.id}>
              {observation.observation} <small>· {observation.source} · {observation.observed_at ? new Date(observation.observed_at).toLocaleDateString() : 'Date unavailable'} · {humanizeIdentifier(observation.evidence_quality)} quality</small>
              {observation.source_url && <div><a href={observation.source_url} target="_blank" rel="noreferrer">Open inspected source</a></div>}
              {observation.scope_limitations && <small>{observation.scope_limitations}</small>}
            </li>)}</ul></div>}
            {item.missing_information.length > 0 && <div><strong>Still to verify</strong><ul>{item.missing_information.map((entry) => <li key={entry}>{entry}</li>)}</ul></div>}
            {item.contradictory_evidence.length > 0 && <div><strong>Contradictory evidence</strong><ul>{item.contradictory_evidence.map((entry, index) => <li key={`${entry.source_url}-${index}`}>Opposing observations on {entry.source_url}</li>)}</ul></div>}
            <div><strong>Suggested verification</strong><ul>{item.recommended_verification_steps.map((entry) => <li key={entry}>{entry}</li>)}</ul></div>
            <div><strong>Possible deliverables</strong><ul>{item.possible_project_deliverables.map((entry) => <li key={entry}>{entry}</li>)}</ul></div>
            <label style={{ display: 'flex', gap: '8px', alignItems: 'center' }}><input type="checkbox" checked={dismissed.includes(item.service)} onChange={(event) => {
              setDismissed(event.target.checked ? [...dismissed, item.service] : dismissed.filter((value) => value !== item.service)); setPreferencesDirty(true);
            }} /> Dismiss this suggestion</label>
          </article>)}
        </div>
        <p><small>Qualification rules and thresholds are unchanged. Missing provider website details, uncertain identity, DNS or access failures, category, and published contact channels do not establish service need.</small></p>
      </>}
    </section>}

    {tab === 'plans' && <section aria-label="Project planning" style={{ display: 'grid', gap: '12px' }}>
      {plans.isLoading && <p role="status">Loading project plans…</p>}
      {plans.isError && <p role="alert">Project plans are unavailable. Refresh before editing.</p>}
      {!plans.isLoading && !plans.isError && <div style={buttonRow}>
        <label style={fieldStyle}>Saved project plan
          <select aria-label="Saved project plan" value={planId} onChange={(event) => choosePlan(event.target.value)}><option value="">Create a new plan</option>{(plans.data || []).map((item) => <option key={item.id} value={item.id}>{item.title}{item.archived ? ' · archived' : ''}</option>)}</select>
        </label>
        {!planId && <Button type="button" variant="outline" disabled={createPlan.isPending || !selected.length}
          onClick={() => createPlan.mutate({ title: 'Project plan', selected_services: selected })}>CREATE FROM SELECTED SERVICES</Button>}
      </div>}
      {plan && <><TextField label="Project title" rows={1} value={planTitle} onChange={setPlanTitle} maxLength={160} />
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(280px, 100%), 1fr))', gap: '12px' }}>
          <fieldset style={{ border: '1px solid var(--gray-light)', padding: '12px', display: 'grid', gap: '6px' }}>
            <legend>Services included in this proposed plan</legend>
            {SERVICE_IDS.map((service) => <label key={service} style={{ display: 'flex', gap: '7px', alignItems: 'center' }}>
              <input type="checkbox" checked={(planContent?.selected_services || []).includes(service)} onChange={(event) => {
                const prior = planContent?.selected_services || [];
                updatePlanContent('selected_services', event.target.checked ? [...prior, service] : prior.filter((value) => value !== service));
              }} /> {humanizeIdentifier(service)}
            </label>)}
          </fieldset>
          <TextList label="Proposed objectives" value={planContent?.objectives || []} onChange={(value) => updatePlanContent('objectives', value)} />
          <TextList label="Requirements" value={planContent?.requirements || []} onChange={(value) => updatePlanContent('requirements', value)} />
          <TextList label="Possible deliverables" value={planContent?.deliverables || []} onChange={(value) => updatePlanContent('deliverables', value)} />
          <TextField label="Optional milestones · one per line: title | description | duration" value={toMilestoneLines(planContent?.milestones)} rows={3} onChange={(value) => updatePlanContent('milestones', fromMilestoneLines(value))} />
          <TextField label="Your effort estimates · one per line: title | hours | note" value={toEstimateLines(planContent?.estimates)} rows={3} onChange={(value) => updatePlanContent('estimates', fromEstimateLines(value))} />
          <TextList label="Assumptions to verify" value={planContent?.assumptions || []} onChange={(value) => updatePlanContent('assumptions', value)} />
          <TextList label="Dependencies" value={planContent?.dependencies || []} onChange={(value) => updatePlanContent('dependencies', value)} />
          <TextList label="Client confirmation needed" value={planContent?.client_confirmations || []} onChange={(value) => updatePlanContent('client_confirmations', value)} />
          <TextList label="Out of scope" value={planContent?.out_of_scope || []} onChange={(value) => updatePlanContent('out_of_scope', value)} />
          <TextField label="Internal planning notes" value={planContent?.internal_notes || ''} onChange={(value) => updatePlanContent('internal_notes', value)} />
        </div>
        <div style={buttonRow}><Button type="button" disabled={!planDirty || pending} onClick={savePlanClick}>SAVE PROJECT PLAN</Button>
          <Button type="button" variant="outline" disabled={pending || planDirty} onClick={async () => {
            try { const saved = (await api.patch(`/v1/project-plans/${plan.id}`, { version: plan.version, archived: !plan.archived })).data.data; await invalidate(); setPlanBaseline(JSON.stringify({ title: saved.title, content: saved.content })); setMessage(saved.archived ? 'Project plan archived.' : 'Project plan restored.'); }
            catch { setError('The project plan archive state was not saved. Refresh and retry.'); }
          }}>{plan.archived ? 'RESTORE PLAN' : 'ARCHIVE PLAN'}</Button>
          <Button type="button" variant="outline" disabled={pending} onClick={async () => {
            if (!window.confirm('Delete this plan? Linked proposals will remain and become independent drafts.')) return;
            try { await api.delete(`/v1/project-plans/${plan.id}`); setPlanId(''); setPlanContent(null); setPlanBaseline(''); await invalidate(); setMessage('Project plan deleted; linked proposals remain as drafts.'); }
            catch { setError('The project plan could not be deleted. Existing saved content is unchanged.'); }
          }}>DELETE PLAN</Button></div>
        <p><small>Template text describes possible work only. It is not a conclusion that this business requires the work.</small></p>
      </>}
      {!plan && !plans.isLoading && !plans.isError && <p>Choose one or more services in Research to create an editable starting plan. No services are selected automatically.</p>}
    </section>}

    {tab === 'proposals' && <section aria-label="Proposal drafts" style={{ display: 'grid', gap: '12px' }}>
      {proposals.isLoading && <p role="status">Loading proposal drafts…</p>}
      {proposals.isError && <p role="alert">Proposal drafts are unavailable. Refresh before editing.</p>}
      {!proposals.isLoading && !proposals.isError && <div style={buttonRow}>
        <label style={fieldStyle}>Saved draft
          <select aria-label="Saved proposal draft" value={proposalId} onChange={(event) => chooseProposal(event.target.value)}><option value="">Create a new draft</option>{(proposals.data || []).map((item) => <option key={item.id} value={item.id}>{item.title}{item.archived ? ' · archived' : ''}</option>)}</select>
        </label>
      </div>}
      <TextField label="Proposal title" rows={1} value={proposalTitle} onChange={setProposalTitle} maxLength={180} />
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(220px, 100%), 1fr))', gap: '12px' }}>
        <label style={fieldStyle}>Draft status
          <select value={proposalStatus} onChange={(event) => setProposalStatus(event.target.value)}><option value="draft">Working draft</option><option value="prepared">Prepared by you</option></select>
        </label>
        <label style={fieldStyle}>Project plan reference
          <select aria-label="Proposal project plan" value={proposalPlanId} onChange={(event) => setProposalPlanId(event.target.value)}><option value="">No linked project plan</option>{(plans.data || []).filter((item) => !item.archived).map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}</select>
        </label>
      </div>
      {proposal?.requires_review && <p role="alert">Evidence changed, became stale or could not be verified. Review factual claims before using this draft. Historical revisions remain marked as historical.</p>}
      {proposal?.requires_review && <section style={boxStyle} aria-label="New evidence to review">
        <h3 style={{ margin: 0 }}>Current observations to review</h3>
        <p>These are current research observations and have not yet been attached to this proposal revision.</p>
        <p>Current evidence state: {humanizeIdentifier(research.data?.evidence_state || proposal.current_evidence?.state)}</p>
        {research.data?.verified_observations?.length > 0
          ? <ul>{research.data.verified_observations.map((item) => <li key={item.id}>{item.observation} <small>· {item.source_url} · {item.observed_at ? new Date(item.observed_at).toLocaleDateString() : 'Date unavailable'} · {humanizeIdentifier(item.evidence_quality)}</small></li>)}</ul>
          : <p>No current identity-verified website observations are available. Review the missing, uncertain or stale evidence before relying on prior facts.</p>}
        <Button type="button" variant="outline" disabled={proposalDirty || pending} onClick={async () => {
          setError(''); setMessage('');
          if (!window.confirm('Record that you reviewed the current evidence references for this draft? This creates a new version and does not send the proposal.')) return;
          try {
            const refreshed = await research.refetch();
            const digest = refreshed.data?.evidence_digest;
            if (!digest) throw new Error('missing_evidence_snapshot');
            await api.patch(`/v1/proposals/${proposal.id}`, { version: proposal.version, reviewed_evidence_digest: digest });
            await invalidate();
            setMessage('Current evidence references were recorded in a new local proposal version.');
          } catch {
            setError('Evidence references were not refreshed. Reopen Research and check the current evidence first.');
          }
        }}>I REVIEWED THESE EVIDENCE REFERENCES</Button>
      </section>}
      <TextField label="Client overview · user supplied, unverified text" value={proposalContent.client_overview} onChange={(value) => updateProposalContent('client_overview', value)} rows={3} maxLength={4000} hint="Do not treat this free text as independently verified business evidence." />
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(280px, 100%), 1fr))', gap: '12px' }}>
        <TextList label="Proposed objectives" value={proposalContent.objectives} onChange={(value) => updateProposalContent('objectives', value)} />
        <TextList label="Assumptions" value={proposalContent.assumptions} onChange={(value) => updateProposalContent('assumptions', value)} />
        <TextList label="Questions to confirm" value={proposalContent.questions_for_confirmation} onChange={(value) => updateProposalContent('questions_for_confirmation', value)} />
        <TextList label="Scope of work" value={proposalContent.scope} onChange={(value) => updateProposalContent('scope', value)} />
        <TextList label="Possible deliverables" value={proposalContent.deliverables} onChange={(value) => updateProposalContent('deliverables', value)} />
        <TextField label="Estimated timeline · one per line: title | description | duration" value={toMilestoneLines(proposalContent.timeline)} onChange={(value) => updateProposalContent('timeline', fromMilestoneLines(value))} />
        <TextList label="Exclusions" value={proposalContent.exclusions} onChange={(value) => updateProposalContent('exclusions', value)} />
        <TextList label="Next steps" value={proposalContent.next_steps} onChange={(value) => updateProposalContent('next_steps', value)} />
      </div>
      <div style={boxStyle}>
        <h3 style={{ margin: 0 }}>User controlled quotation</h3>
        <p style={{ margin: 0 }}>No default market prices, tax rates, exchange rates or client budgets are supplied.</p>
        <label style={fieldStyle}>Currency
          <select value={pricing.currency} onChange={(event) => setPricing({ ...pricing, currency: event.target.value })}><option value="PKR">PKR</option><option value="USD">USD</option></select>
        </label>
        {pricing.items.map((item, index) => <div key={index} style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(150px, 100%), 1fr))', gap: '8px', alignItems: 'end' }}>
          <label style={fieldStyle}>Line item<Input aria-label={`Pricing line label ${index + 1}`} style={inputStyle} value={item.label} onChange={(event) => setPricing({ ...pricing, items: pricing.items.map((row, i) => i === index ? { ...row, label: event.target.value } : row) })} /></label>
          <label style={fieldStyle}>Service<select aria-label={`Pricing line service ${index + 1}`} value={item.service || ''} onChange={(event) => setPricing({ ...pricing, items: pricing.items.map((row, i) => i === index ? { ...row, service: event.target.value || null } : row) })}><option value="">General item</option>{SERVICE_IDS.map((id) => <option key={id} value={id}>{humanizeIdentifier(id)}</option>)}</select></label>
          <label style={fieldStyle}>Billing<select aria-label={`Pricing line billing ${index + 1}`} value={item.billing_type} onChange={(event) => setPricing({ ...pricing, items: pricing.items.map((row, i) => i === index ? { ...row, billing_type: event.target.value, recurrence: event.target.value === 'recurring' ? row.recurrence || 'monthly' : null } : row) })}><option value="fixed">Fixed</option><option value="hourly">Hourly estimate</option><option value="recurring">Recurring</option></select></label>
          <label style={fieldStyle}>Rate / amount<input aria-label={`Pricing line amount ${index + 1}`} style={inputStyle} type="number" min="0" step="0.01" value={item.amount} onChange={(event) => setPricing({ ...pricing, items: pricing.items.map((row, i) => i === index ? { ...row, amount: event.target.value } : row) })} /></label>
          <label style={fieldStyle}>Quantity / hours<input aria-label={`Pricing line quantity ${index + 1}`} style={inputStyle} type="number" min="0.01" step="0.01" value={item.quantity} onChange={(event) => setPricing({ ...pricing, items: pricing.items.map((row, i) => i === index ? { ...row, quantity: event.target.value } : row) })} /></label>
          {item.billing_type === 'recurring' && <label style={fieldStyle}>Repeats<select value={item.recurrence || 'monthly'} onChange={(event) => setPricing({ ...pricing, items: pricing.items.map((row, i) => i === index ? { ...row, recurrence: event.target.value } : row) })}><option value="weekly">Weekly</option><option value="monthly">Monthly</option><option value="yearly">Yearly</option></select></label>}
          <Button type="button" variant="outline" onClick={() => setPricing({ ...pricing, items: pricing.items.filter((_, i) => i !== index) })}>REMOVE LINE</Button>
        </div>)}
        <div style={buttonRow}><Button type="button" variant="outline" disabled={pricing.items.length >= 30} onClick={() => setPricing({ ...pricing, items: [...pricing.items, { label: '', service: null, billing_type: 'fixed', amount: '0', quantity: '1', recurrence: null }] })}>ADD PRICING LINE</Button></div>
        {['discount', 'tax'].map((key) => <div key={key} style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(180px, 100%), 1fr))', gap: '8px' }}>
          <label style={fieldStyle}>{key === 'discount' ? 'Optional discount' : 'Optional tax entered by you'}
            <select value={pricing[key].mode} onChange={(event) => setPricing({ ...pricing, [key]: { mode: event.target.value, value: event.target.value === 'none' ? '0' : pricing[key].value } })}><option value="none">None</option><option value="amount">Amount</option><option value="percent">Percentage</option></select>
          </label>
          <label style={fieldStyle}>Value<input style={inputStyle} type="number" min="0" step="0.01" disabled={pricing[key].mode === 'none'} value={pricing[key].value} onChange={(event) => setPricing({ ...pricing, [key]: { ...pricing[key], value: event.target.value } })} /></label>
        </div>)}
        <TextField label="Optional payment milestones · one per line: label | percent | due description" value={toPaymentLines(pricing.payment_milestones)} onChange={(value) => setPricing({ ...pricing, payment_milestones: fromPaymentLines(value) })} />
        {pricingPreview.isError && <p role="alert">The entered quotation is invalid. Check amounts, discounts, tax and payment milestones.</p>}
        {currentTotals?.has_pricing && <div><strong>One-time subtotal:</strong> {formatMoney(currentTotals.subtotal_minor, currentTotals.currency)}
          <p>Discount: {formatMoney(currentTotals.discount_minor, currentTotals.currency)} · Tax entered by you: {formatMoney(currentTotals.tax_minor, currentTotals.currency)}</p>
          <p><strong>One-time total:</strong> {formatMoney(currentTotals.total_minor, currentTotals.currency)}</p>
          {Object.entries(currentTotals.recurring_minor_by_period || {}).map(([period, amount]) => <p key={period}>Recurring {period}: {formatMoney(amount, currentTotals.currency)}</p>)}
        </div>}
      </div>
      <div style={buttonRow}>
        <Button type="button" disabled={!proposalDirty || pending} onClick={saveProposalClick}>{proposal ? 'SAVE NEW REVISION' : 'SAVE PROPOSAL DRAFT'}</Button>
        <Button type="button" variant="outline" onClick={() => setShowPreview(!showPreview)} aria-expanded={showPreview}>PREVIEW DRAFT</Button>
        {proposal && <><Button type="button" variant="outline" disabled={pending} onClick={() => duplicateProposal.mutate()}>DUPLICATE DRAFT</Button>
          <Button type="button" variant="outline" onClick={() => setShowRevisions(!showRevisions)} aria-expanded={showRevisions}>VERSION HISTORY</Button>
          <Button type="button" variant="outline" disabled={pending || proposalDirty} onClick={async () => {
            try { await api.patch(`/v1/proposals/${proposal.id}`, { version: proposal.version, archived: !proposal.archived }); await invalidate(); setMessage(proposal.archived ? 'Proposal draft restored.' : 'Proposal draft archived.'); }
            catch { setError('The proposal archive state was not saved. Refresh and retry.'); }
          }}>{proposal.archived ? 'RESTORE DRAFT' : 'ARCHIVE DRAFT'}</Button>
          <Button type="button" variant="destructive" disabled={pending} onClick={async () => {
            if (!window.confirm('Delete this proposal and its saved revisions? This cannot be undone.')) return;
            try { await api.delete(`/v1/proposals/${proposal.id}`); setProposalId(''); setProposalBaseline(''); await invalidate(); setMessage('Proposal draft and its versions were deleted.'); }
            catch { setError('The proposal could not be deleted. Its saved versions are unchanged.'); }
          }}>DELETE DRAFT</Button></>}
      </div>
      {showPreview && <article style={boxStyle} aria-label="Proposal preview">
        <h3>{proposalTitle || 'Proposal draft'}</h3><p><small>{proposalStatus === 'prepared' ? 'Prepared by you · not sent' : 'Working draft · not sent or published'}</small></p>
        {proposal?.requires_review && <p role="alert">Evidence needs review before any factual claim is used.</p>}
        {proposalContent.client_overview && <section><h4>Client overview</h4><p><strong>User supplied, not independently verified.</strong></p><p>{proposalContent.client_overview}</p></section>}
        {research.data?.verified_observations?.length > 0 && <section><h4>Current verified observations</h4><ul>{research.data.verified_observations.map((item) => <li key={item.id}>{item.observation} <small>· {item.source_url} · {item.observed_at ? new Date(item.observed_at).toLocaleDateString() : ''}</small></li>)}</ul></section>}
        {[['Objectives', proposalContent.objectives], ['Assumptions', proposalContent.assumptions], ['Questions to confirm', proposalContent.questions_for_confirmation], ['Scope of work', proposalContent.scope], ['Possible deliverables', proposalContent.deliverables], ['Exclusions', proposalContent.exclusions], ['Next steps', proposalContent.next_steps]].map(([heading, items]) => items.length > 0 && <section key={heading}><h4>{heading}</h4><ul>{items.map((item) => <li key={item}>{item}</li>)}</ul></section>)}
        {proposalContent.timeline.length > 0 && <section><h4>Estimated timeline</h4><ol>{proposalContent.timeline.map((item, index) => <li key={`${item.title}-${index}`}>{item.title}{item.description ? ` · ${item.description}` : ''}{item.duration ? ` · ${item.duration}` : ''}</li>)}</ol></section>}
        {currentTotals?.has_pricing && <section><h4>Quotation</h4><p>One-time total: {formatMoney(currentTotals.total_minor, currentTotals.currency)}</p>{Object.entries(currentTotals.recurring_minor_by_period || {}).map(([period, amount]) => <p key={period}>Recurring {period}: {formatMoney(amount, currentTotals.currency)}</p>)}</section>}
        {pricing.items.length > 0 && <section><h4>Quotation</h4><p>Amounts are user-entered. Calculated proposal totals appear after saving.</p><ul>{pricing.items.map((item, index) => <li key={index}>{item.label || 'Untitled line'} · {item.currency || pricing.currency} {item.amount} × {item.quantity}{item.billing_type === 'recurring' ? ` · ${item.recurrence}` : ''}</li>)}</ul></section>}
      </article>}
      {showRevisions && <section aria-label="Proposal version history" style={boxStyle}><h3 style={{ margin: 0 }}>Saved versions</h3>{revisions.isLoading && <p role="status">Loading versions…</p>}{revisions.isError && <p role="alert">Version history is unavailable.</p>}{(revisions.data || []).map((item) => <details key={item.id}><summary>Version {item.version} · {new Date(item.created_at).toLocaleString()}</summary><p>{item.historical_evidence_may_be_stale ? 'Historical evidence may be stale; these notes are provenance only.' : 'Evidence references match the current snapshot.'}</p><pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{JSON.stringify(item.snapshot, null, 2)}</pre></details>)}</section>}
      <p><small>Drafts stay local to this workspace. There is no send, contact, export, payment or billing action.</small></p>
    </section>}
  </section>;
}
