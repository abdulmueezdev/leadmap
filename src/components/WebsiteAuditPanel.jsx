import React, { useEffect, useMemo, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Activity, ExternalLink, Globe2, History, RefreshCw, ShieldAlert, XCircle } from 'lucide-react';
import Button from './ui/Button';
import Input from './ui/Input';
import { humanizeIdentifier } from '../lib/presentation';
import {
  useAssociateWebsite,
  useCancelWebsiteAudit,
  useStartWebsiteAudit,
  useWebsiteAuditDetail,
  useWebsiteAudits,
  useAssessRecommendation,
} from '../hooks/useWebsiteAudits';

const sectionTitle = {
  availability: 'RELIABILITY',
  website_identity: 'WEBSITE IDENTITY',
  mobile: 'MOBILE USABILITY',
  performance: 'PERFORMANCE',
  technical_seo: 'TECHNICAL SEO',
  conversion_capabilities: 'CONVERSION CAPABILITIES',
  technology: 'TECHNOLOGIES',
};

const statusText = {
  provider_supplied: 'Provider supplied · not independently verified',
  user_supplied: 'User supplied · candidate association',
  verified_official: 'Identity independently corroborated',
  candidate_uncertain: 'Candidate · association uncertain',
  unavailable: 'Website information unavailable',
  inspection_failed: 'Website inspection failed',
};

const retryableErrors = new Set([
  'dns_temporary_failure', 'dns_timeout', 'dns_resolver_failure', 'network_connectivity_failure',
  'request_timeout', 'connection_failure', 'tls_handshake_failure',
  'server_error', 'rate_limited', 'inspection_capacity', 'worker_queue_timeout', 'worker_timeout', 'audit_dispatch_failed', 'worker_start_timeout',
]);

const failureMessage = (audit) => {
  const code = audit?.error_code;
  const status = audit?.metrics?.failure?.http_status ?? audit?.metrics?.failure?.robots_status;
  const statusSuffix = status ? ` (HTTP ${status})` : '';
  const messages = {
    dns_failure: 'DNS returned no address for this hostname at the time checked. This does not establish that the business has no website.',
    dns_temporary_failure: 'The DNS resolver reported a temporary failure. No website page was fetched; retry later if the candidate URL is still believed to be correct.',
    dns_timeout: 'The bounded DNS lookup timed out. No website page was fetched; this does not establish that the business has no website.',
    dns_resolver_failure: 'The DNS resolver could not complete the lookup. No website page was fetched; the cause is not known to be a missing website.',
    network_connectivity_failure: 'The local network path was unavailable during the check. No website page was fetched.',
    restricted_host: 'The destination did not pass LeadMap’s public-network safety checks, so no page was inspected.',
    robots_disallowed: 'The site’s robots.txt explicitly disallows this inspection. No page content was fetched.',
    robots_unavailable: `LeadMap could not retrieve a usable robots.txt${statusSuffix}. Inspection stopped under the conservative access policy.`,
    robots_unreachable: `The robots.txt endpoint was unreachable${statusSuffix}. Inspection stopped under the conservative access policy.`,
    robots_invalid_content_type: 'The robots.txt URL returned a non-text response, so LeadMap stopped before inspecting pages.',
    robots_redirect_limit: 'The robots.txt redirect chain exceeded the safe limit, so LeadMap stopped before inspecting pages.',
    certificate_error: 'TLS certificate verification failed. LeadMap did not accept the certificate.',
    tls_handshake_failure: 'The website’s TLS handshake failed before an HTTP response was received.',
    request_timeout: 'The website did not respond within the bounded request time.',
    connection_failure: 'LeadMap could not establish a connection to the website.',
    access_requires_auth: `The website requested authentication${statusSuffix}.`,
    access_forbidden: `The website denied this request${statusSuffix}.`,
    rate_limited: `The website rate limited this request${statusSuffix}.`,
    response_too_large: 'The page exceeded the bounded response size for this audit.',
    server_error: `The website returned a server error${statusSuffix}.`,
    unsupported_content_type: 'The website did not return an HTML page for inspection.',
    inspection_capacity: 'LeadMap’s bounded audit capacity is currently full.',
    static_markup_incomplete: 'Static page content appeared incomplete. Findings describe only content available in the inspected HTML.',
    page_inspection_incomplete: 'One or more selected pages could not be inspected. Findings from successful pages remain available.',
    analyzer_failure: 'One or more static analyzers failed. Findings from analyzers that completed remain available.',
  };
  return messages[code] || `LeadMap could not complete this audit${statusSuffix}. The result does not establish permanent website failure.`;
};

const stageText = {
  queued: 'Queued',
  resolving: 'Resolving website address',
  resolving_robots_destination: 'Checking robots.txt destination',
  robots_dns_resolution: 'Resolving robots.txt destination',
  fetching_robots: 'Checking robots.txt access policy',
  resolving_page_destination: 'Resolving page destination',
  fetching_page: 'Fetching an allowed page',
  discovering_pages: 'Selecting relevant site pages',
  analyzing_static_html: 'Analyzing inspected HTML',
  completed: 'Completed',
  failed: 'Stopped',
  cancelled: 'Cancelled',
};

const Badge = ({ children, tone = 'neutral' }) => (
  <span style={{
    display: 'inline-block', padding: '3px 7px', border: '1px solid var(--border)',
    background: tone === 'alert' ? '#fff1ed' : 'var(--gray-light)', color: 'var(--black)',
    fontSize: '10px', fontFamily: 'var(--font-ui)', textTransform: 'uppercase', letterSpacing: '.04em',
  }}>{children}</span>
);

const Finding = ({ item }) => (
  <article style={{ borderTop: '1px solid var(--border)', padding: '14px 0', display: 'grid', gap: '7px' }}>
    <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
      <strong style={{ fontFamily: 'var(--font-ui)', fontSize: '13px' }}>{item.title}</strong>
      <Badge tone={item.severity === 'high' || item.severity === 'critical' ? 'alert' : 'neutral'}>{humanizeIdentifier(item.severity)}</Badge>
      <Badge>{humanizeIdentifier(item.observation_status)}</Badge>
      <Badge>{item.evidence_confidence} confidence</Badge>
    </div>
    <div style={{ fontFamily: 'var(--font-body)', fontSize: '13px', lineHeight: 1.5 }}>{item.observation}</div>
    {item.measurement_values && Object.keys(item.measurement_values).length > 0 && (
      <pre style={{ margin: 0, padding: '8px', background: 'var(--gray-light)', whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', fontSize: '11px' }}>
        {JSON.stringify(item.measurement_values, null, 2)}
      </pre>
    )}
    {item.scope_limitations && <small style={{ color: 'var(--gray-mid)', lineHeight: 1.4 }}>Scope: {item.scope_limitations}</small>}
    {item.suggested_next_action && <small style={{ lineHeight: 1.4 }}>Next step: {item.suggested_next_action}</small>}
    {item.source_url && <a href={item.source_url} target="_blank" rel="noreferrer" style={{ fontSize: '12px', overflowWrap: 'anywhere' }}>Evidence page <ExternalLink size={12} /></a>}
  </article>
);

const classificationText = {
  evidence_supported: 'Evidence-supported website issue',
  requires_verification: 'Potential opportunity requiring verification',
  minor_improvement: 'Minor technical improvement',
};

const Recommendation = ({ auditId, item, allFindings }) => {
  const [reason, setReason] = useState('');
  const assessment = useAssessRecommendation(auditId, item.id);
  const findings = allFindings.filter((finding) => item.evidence_finding_ids.includes(finding.id));

  const review = async (state) => {
    try {
      await assessment.mutateAsync({ state, reason: reason.trim() });
      setReason('');
    } catch {
      // The mutation state shows the failure and preserves the reason for retry.
    }
  };

  return (
    <article aria-label={humanizeIdentifier(item.service_category)} style={{ borderTop: '1px solid var(--border)', padding: '14px 0', display: 'grid', gap: '8px' }}>
      <strong>{humanizeIdentifier(item.service_category)}</strong>
      <div><Badge>{classificationText[item.classification] || 'Historical automated suggestion'}</Badge></div>
      {item.observation && <span style={{ fontSize: '13px' }}>{item.observation}</span>}
      <span style={{ fontSize: '13px' }}>{item.rationale}</span>
      <small>{humanizeIdentifier(item.evidence_confidence)} evidence confidence{item.human_verification_required && ' · Human verification required'}</small>
      <small>Buying interest is not assessed by website evidence.</small>
      {item.inspection_limitations.map((limit) => <small key={limit}>{limit}</small>)}
      <details>
        <summary>Supporting findings ({findings.length})</summary>
        {findings.map((finding) => <Finding key={finding.id} item={finding} />)}
      </details>
      {item.assessment && <div role="status" style={{ padding: '8px', background: 'var(--gray-light)' }}>
        <strong>User assessment · {humanizeIdentifier(item.assessment.state)} (attested)</strong>
        <div>{item.assessment.reason}</div>
      </div>}
      <Input aria-label="Assessment reason" label="Assessment reason" value={reason} maxLength={500} onChange={(event) => setReason(event.target.value)} />
      <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
        <Button type="button" variant="outline" disabled={!reason.trim() || assessment.isPending} onClick={() => review('confirmed')}>CONFIRM</Button>
        <Button type="button" variant="outline" disabled={!reason.trim() || assessment.isPending} onClick={() => review('dismissed')}>DISMISS</Button>
      </div>
      {assessment.isError && <small role="alert">Could not save the assessment. Try again.</small>}
    </article>
  );
};

const websiteKey = (url) => {
  try { return url ? new URL(url).href : null; } catch { return url; }
};

const WebsiteAuditPanel = ({ lead }) => {
  const queryClient = useQueryClient();
  const [websiteUrl, setWebsiteUrl] = useState(lead.website || '');
  const [replacementRationale, setReplacementRationale] = useState('');
  const [selectedAuditId, setSelectedAuditId] = useState(null);
  const [notice, setNotice] = useState('');
  const auditsQuery = useWebsiteAudits(lead.id);
  const audits = auditsQuery.data || [];
  const latest = audits[0];
  const active = audits.find((audit) => ['pending', 'running'].includes(audit.status));
  const displayAuditId = selectedAuditId || active?.id || latest?.id;
  const auditQuery = useWebsiteAuditDetail(displayAuditId);
  const audit = auditQuery.data;
  const previousCandidate = audit && websiteKey(audit.website_url) !== websiteKey(lead.website);
  const savedWebsiteSelected = websiteKey(websiteUrl.trim()) === websiteKey(lead.website);
  const replacingStrongAssociation = ['provider_supplied', 'verified_official'].includes(lead.website_association_status)
    && websiteKey(websiteUrl.trim()) !== websiteKey(lead.website);
  useEffect(() => {
    if (['completed', 'partial', 'failed', 'cancelled'].includes(audit?.status)) {
      queryClient.invalidateQueries({ queryKey: ['qualification'] });
    }
  }, [audit?.id, audit?.status, queryClient]);
  const associate = useAssociateWebsite(lead.id);
  const startAudit = useStartWebsiteAudit(lead.id);
  const cancelAudit = useCancelWebsiteAudit(lead.id);

  useEffect(() => { setWebsiteUrl(lead.website || ''); }, [lead.website]);
  useEffect(() => {
    if (active?.id) setSelectedAuditId(active.id);
  }, [active?.id]);

  const groupedFindings = useMemo(() => {
    const groups = new Map();
    (audit?.findings || []).forEach((finding) => {
      const items = groups.get(finding.category) || [];
      items.push(finding);
      groups.set(finding.category, items);
    });
    return groups;
  }, [audit?.findings]);

  const handleSaveWebsite = async (event) => {
    event.preventDefault();
    setNotice('');
    try {
      const response = await associate.mutateAsync({ websiteUrl: websiteUrl.trim(), replacementRationale });
      setNotice(response.message);
      setSelectedAuditId(null);
    } catch (error) {
      setNotice(error?.response?.data?.detail || 'Could not save this website candidate.');
    }
  };

  const handleStartAudit = async () => {
    if (!lead.website || !savedWebsiteSelected || associate.isPending || active) return;
    setNotice('');
    try {
      const result = await startAudit.mutateAsync();
      setSelectedAuditId(result.id);
    } catch (error) {
      setNotice(error?.response?.data?.detail || 'Could not start the website audit.');
    }
  };

  const handleCancel = async () => {
    if (!active) return;
    try {
      await cancelAudit.mutateAsync(active.id);
      setNotice('Cancellation requested. The worker will stop between page requests.');
    } catch {
      setNotice('Could not request cancellation.');
    }
  };

  return (
    <section aria-label="Website intelligence" style={{ display: 'grid', gap: '16px' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
        <Globe2 size={20} />
        <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '20px', margin: 0 }}>WEBSITE INTELLIGENCE</h2>
      </div>
      <div style={{ background: 'var(--white)', border: 'var(--border)', padding: '20px', display: 'grid', gap: '16px' }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '16px', flexWrap: 'wrap' }}>
          <div style={{ display: 'grid', gap: '7px', minWidth: '220px', flex: 1 }}>
            <strong style={{ fontFamily: 'var(--font-ui)', fontSize: '13px' }}>WEBSITE OVERVIEW</strong>
            <div style={{ fontSize: '13px', overflowWrap: 'anywhere' }}>{lead.website || 'Website information unavailable'}</div>
            <Badge>{statusText[lead.website_association_status] || 'Website association unknown'}</Badge>
            {lead.website_source && <small>Source: {lead.website_source}</small>}

          </div>
          <form onSubmit={handleSaveWebsite} style={{ display: 'flex', flex: '1 1 420px', gap: '8px', alignItems: 'flex-end', flexWrap: 'wrap' }}>
            <div style={{ flex: '1 1 240px' }}>
              <Input aria-label="Website URL" label="Add or update a candidate website" placeholder="https://business.example" value={websiteUrl} onChange={(event) => setWebsiteUrl(event.target.value)} />
              {replacingStrongAssociation && <Input aria-label="Website association replacement reason" label="Document why the stronger association is being replaced" value={replacementRationale} onChange={(event) => setReplacementRationale(event.target.value)} maxLength={500} minLength={12} required />}
            </div>
            <Button type="submit" variant="outline" disabled={associate.isPending || (replacingStrongAssociation && replacementRationale.trim().length < 12)}>{associate.isPending ? 'SAVING…' : 'SAVE CANDIDATE'}</Button>
          </form>
        </div>
        {lead.provider_website_candidates?.length > 0 && <div role="group" aria-label="Provider website candidates" style={{ display: 'grid', gap: '8px' }}>
          <strong style={{ fontSize: '13px' }}>Provider-supplied website candidates · unverified</strong>
          <ul style={{ margin: 0, paddingLeft: '20px', display: 'grid', gap: '8px' }}>
            {lead.provider_website_candidates.map((candidate) => <li key={candidate} style={{ overflowWrap: 'anywhere' }}>
              <code>{candidate}</code>{' '}
              <Button type="button" variant="outline" onClick={() => setWebsiteUrl(candidate)}>USE AS CANDIDATE</Button>
            </li>)}
          </ul>
          <small>Selecting a URL only fills the candidate field. Save it before an audit; provider candidates do not establish business identity.</small>
        </div>}
        {!lead.website && <div style={{ fontSize: '12px', color: 'var(--gray-mid)' }}>Add a candidate URL from your own research. LeadMap checks for matching business evidence during the audit.</div>}
        {notice && <div role="status" style={{ fontSize: '13px', padding: '9px', background: 'var(--gray-light)' }}>{notice}</div>}
        <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
          <Button onClick={handleStartAudit} disabled={!lead.website || !savedWebsiteSelected || associate.isPending || startAudit.isPending || Boolean(active)}>
            <Activity size={15} style={{ marginRight: '7px' }} />
            {startAudit.isPending ? 'QUEUING…' : audits.length ? 'RE-AUDIT WEBSITE' : 'START WEBSITE AUDIT'}
          </Button>
          {active && <Button variant="outline" onClick={handleCancel} disabled={cancelAudit.isPending}><XCircle size={15} style={{ marginRight: '7px' }} />{cancelAudit.isPending ? 'CANCELLING…' : 'CANCEL AUDIT'}</Button>}
          {audit?.status === 'running' && <span aria-live="polite" style={{ fontSize: '12px' }}>{stageText[audit.analyzer_status?.pipeline_stage] || 'Working'} · page {audit.progress_current} of {audit.progress_total || '…'}</span>}
        </div>
      </div>

      {audit?.status === 'pending' || audit?.status === 'running' ? (
        <div role="status" style={{ border: 'var(--border)', padding: '12px', background: 'var(--gray-light)', display: 'flex', gap: '8px', alignItems: 'center' }}>
          <Activity size={16} /> Website check: {humanizeIdentifier(audit.status)}. Progress is saved between page requests.
        </div>
      ) : null}
      {previousCandidate && <div role="status">Historical audit for {audit.website_url}. Start an audit to inspect the current candidate.</div>}
      {audit && audit.identity_status === 'candidate_uncertain' && ['completed', 'partial'].includes(audit.status) && <div role="status">Website association uncertain. Findings describe the candidate pages.</div>}
      {audit?.status === 'partial' && <div role="status" style={{ border: 'var(--border)', padding: '12px', background: 'var(--gray-light)', display: 'flex', gap: '8px', alignItems: 'center' }}><ShieldAlert size={16} /> <span><strong>Partial static audit. </strong>{failureMessage(audit)}</span></div>}
      {audit?.status === 'failed' && <div role="status" style={{ border: 'var(--border)', padding: '12px', display: 'grid', gap: '8px' }}><span><strong>{['robots_disallowed', 'restricted_host', 'access_requires_auth', 'access_forbidden', 'rate_limited'].includes(audit.error_code) ? 'Restricted website. ' : 'Audit stopped. '}</strong>{failureMessage(audit)}</span>{!previousCandidate && retryableErrors.has(audit.error_code) && <Button variant="outline" onClick={handleStartAudit} disabled={startAudit.isPending}>{startAudit.isPending ? 'QUEUING…' : 'RETRY AUDIT'}</Button>}</div>}
      {audit?.status === 'completed' && <div role="status" style={{ border: 'var(--border)', padding: '12px', background: 'var(--gray-light)' }}>Static website audit completed.</div>}
      {audit?.status === 'cancelled' && <div role="status" style={{ border: 'var(--border)', padding: '12px' }}>Audit cancelled. Findings from completed work remain in the audit history.</div>}

      {audit && (
        <div style={{ display: 'grid', gap: '12px' }}>
          <section style={{ background: 'var(--white)', border: 'var(--border)', padding: '18px' }}>
            <h3 style={{ fontFamily: 'var(--font-ui)', fontSize: '13px', marginTop: 0 }}>RELIABILITY AND AUDIT RECORD</h3>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '12px' }}><Badge>{humanizeIdentifier(audit.status)}</Badge><Badge>{humanizeIdentifier(audit.identity_status)}</Badge><Badge>{humanizeIdentifier(audit.identity_confidence)} identity confidence</Badge></div>
            <div style={{ display: 'grid', gap: '7px', fontSize: '12px' }}>
              <div>Created: {audit.created_at ? new Date(audit.created_at).toLocaleString() : 'Not recorded'}</div>
              <div>Completed: {audit.completed_at ? new Date(audit.completed_at).toLocaleString() : 'In progress'}</div>
              <div>Pages inspected: {audit.pages?.filter((page) => page.outcome === 'success').length || 0} · Findings: {audit.finding_count ?? audit.findings?.length ?? 0}</div>
            </div>
          </section>

          {Object.entries(sectionTitle).map(([category, title]) => {
            const items = groupedFindings.get(category) || [];
            return (
              <section key={category} style={{ background: 'var(--white)', border: 'var(--border)', padding: '18px' }}>
                <h3 style={{ fontFamily: 'var(--font-ui)', fontSize: '13px', marginTop: 0 }}>{title}</h3>
                {items.length ? items.map((item) => <Finding key={item.id} item={item} />) : <p style={{ margin: 0, color: 'var(--gray-mid)', fontSize: '13px' }}>No findings were recorded in this section.</p>}
              </section>
            );
          })}

          <section style={{ background: 'var(--white)', border: 'var(--border)', padding: '18px' }}>
            <h3 style={{ fontFamily: 'var(--font-ui)', fontSize: '13px', marginTop: 0 }}>PUBLIC CONTACT CHANNELS</h3>
            <div style={{ fontSize: '13px', marginBottom: '8px' }}>Provider phone: {lead.phone || 'Not provided'}</div>
            {(audit.contacts || []).length ? (audit.contacts || []).map((contact) => (
              <div key={contact.id} style={{ borderTop: '1px solid var(--border)', padding: '10px 0', display: 'grid', gap: '4px', fontSize: '13px' }}>
                <strong>{humanizeIdentifier(contact.contact_type)}: {contact.value}</strong>
                <small>Published on <a href={contact.source_url} target="_blank" rel="noreferrer">{contact.source_url}</a> · not independently deliverability checked</small>
              </div>
            )) : <div style={{ color: 'var(--gray-mid)', fontSize: '13px' }}>No supported public contact links were observed in the inspected pages.</div>}
          </section>

          <section style={{ background: 'var(--white)', border: 'var(--border)', padding: '18px' }}>
            <h3 style={{ fontFamily: 'var(--font-ui)', fontSize: '13px', marginTop: 0 }}>SUGGESTED SERVICES</h3>
            {(audit.recommendations || []).length ? (audit.recommendations || []).map((item) => (
              <Recommendation key={item.id} auditId={audit.id} item={item} allFindings={audit.findings || []} />
            )) : <p style={{ margin: 0, color: 'var(--gray-mid)', fontSize: '13px' }}>No service recommendation qualifies for this audit.</p>}
          </section>

          <section style={{ background: 'var(--white)', border: 'var(--border)', padding: '18px' }}>
            <h3 style={{ fontFamily: 'var(--font-ui)', fontSize: '13px', marginTop: 0 }}>INSPECTED PAGES AND AUDIT HISTORY</h3>
            {(audit.pages || []).map((page) => (
              <div key={`${page.ordinal}:${page.page_url}`} style={{ borderTop: '1px solid var(--border)', padding: '9px 0', fontSize: '12px', overflowWrap: 'anywhere' }}>
                <a href={page.final_url || page.page_url} target="_blank" rel="noreferrer">{page.page_role}: {page.page_url}</a>
                <div>{humanizeIdentifier(page.outcome)} · HTTP {page.http_status ?? 'unknown'} · {page.response_time_ms ?? '—'} ms · {page.response_bytes ?? '—'} bytes · TLS {page.tls_verified == null ? 'unknown' : page.tls_verified ? 'verified' : 'not used'} · robots {page.robots_allowed == null ? 'unknown' : page.robots_allowed ? 'allowed' : 'disallowed'}</div>
              </div>
            ))}
            <div style={{ marginTop: '12px', display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px' }}><RefreshCw size={14} /> Browser measurements unavailable. Rendered layout and real-user performance are outside this audit.</div>
            <div style={{ marginTop: '14px', display: 'flex', alignItems: 'center', gap: '6px', fontSize: '13px' }}><History size={14} /> Prior audits</div>
            {(audits || []).length ? audits.map((history) => (
              <button key={history.id} type="button" aria-pressed={history.id === audit.id} onClick={() => setSelectedAuditId(history.id)} style={{ display: 'inline-flex', gap: '7px', margin: '8px 8px 0 0', padding: '7px', border: '1px solid var(--border)', background: history.id === audit.id ? 'var(--gray-light)' : 'white', cursor: 'pointer' }}>
                {humanizeIdentifier(history.status)} · {history.created_at ? new Date(history.created_at).toLocaleDateString() : 'Date unknown'}
              </button>
            )) : <small>No previous audits.</small>}
          </section>
        </div>
      )}
      {!audit && !auditsQuery.isLoading && <div style={{ background: 'var(--gray-light)', padding: '16px', fontSize: '13px' }}>No website audit yet. Start one after confirming the candidate URL, or save a user-supplied website above.</div>}
    </section>
  );
};

export default WebsiteAuditPanel;
