import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate, useLocation, Link, useSearchParams } from 'react-router-dom';
import { Check, X, Star, Phone, ArrowLeft } from 'lucide-react';
import { useLeadDetail } from '../hooks/useLeads';
import { useOpportunityResults, useScanProgress } from '../hooks/useScan';
import { useSuppressLead } from '../hooks/useSuppression';
import ScoreBadge from '../components/ui/ScoreBadge';
import SignalChip from '../components/ui/SignalChip';
import Button from '../components/ui/Button';
import WebsiteAuditPanel from '../components/WebsiteAuditPanel';
import { LeadQualification } from '../components/QualificationPanel';
import WebsiteInvestigationPanel from '../components/WebsiteInvestigationPanel';
import ProspectManagementPanel from '../components/ProspectManagementPanel';
import { humanizeIdentifier, providerLabel, qualificationStatusLabel } from '../lib/presentation';

const CommercialWorkspacePanel = React.lazy(() => import('../components/CommercialWorkspacePanel'));

const SectionLabel = ({ children }) => (
  <h3 style={{
    fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: '500',
    textTransform: 'uppercase', letterSpacing: '0.1em', color: 'var(--gray-dark)',
    marginBottom: '8px'
  }}>
    {children}
  </h3>
);

const Card = ({ children, style = {} }) => (
  <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '24px', ...style }}>
    {children}
  </div>
);

const SkeletonBox = ({ height, width = '100%', mb = '0' }) => (
  <div className="skeleton" style={{
    height, width, marginBottom: mb
  }} />
);

function safeReturnTo(value, fallback) {
  if (typeof value !== 'string') return fallback;
  try {
    const target = new URL(value, window.location.origin);
    if (target.origin !== window.location.origin || !['/', '/discover', '/leads', '/prospects'].includes(target.pathname)) {
      return fallback;
    }
    return `${target.pathname}${target.search}`;
  } catch {
    return fallback;
  }
}

const Modal = ({ isOpen, onClose, onConfirm, title, body, isPending }) => {
  const modalRef = useRef(null);
  const previousFocusRef = useRef(null);

  useEffect(() => {
    if (isOpen) {
      previousFocusRef.current = document.activeElement;
      
      const focusableElements = modalRef.current?.querySelectorAll(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
      );
      if (focusableElements && focusableElements.length > 0) {
        focusableElements[0].focus();
      }
      
      const handleKeyDown = (e) => {
        if (e.key === 'Escape') {
          onClose();
        }
        if (e.key === 'Tab') {
          const firstElement = focusableElements[0];
          const lastElement = focusableElements[focusableElements.length - 1];
          if (e.shiftKey) {
            if (document.activeElement === firstElement) {
              lastElement.focus();
              e.preventDefault();
            }
          } else {
            if (document.activeElement === lastElement) {
              firstElement.focus();
              e.preventDefault();
            }
          }
        }
      };
      
      document.addEventListener('keydown', handleKeyDown);
      return () => {
        document.removeEventListener('keydown', handleKeyDown);
        if (previousFocusRef.current) {
          previousFocusRef.current.focus();
        }
      };
    }
  }, [isOpen, onClose]);

  if (!isOpen) return null;
  return (
    <div style={{
      position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.6)', 
      display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000, padding: '24px'
    }}>
      <div 
        ref={modalRef}
        role="dialog"
        aria-modal="true"
        style={{ backgroundColor: 'var(--white)', border: 'var(--border)', padding: '28px', maxWidth: '400px', width: '100%' }}
      >
        <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '18px', fontWeight: 'bold' }}>{title}</h2>
        <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-mid)', marginTop: '8px', marginBottom: '24px', lineHeight: 1.5 }}>
          {body}
        </p>
        <div style={{ display: 'flex', gap: '16px', justifyContent: 'flex-end' }}>
          <Button variant="outline" onClick={onClose} disabled={isPending}>CANCEL</Button>
          <Button variant="destructive" style={{ color: 'var(--red)' }} onClick={onConfirm} disabled={isPending}>
            {isPending ? 'SUPPRESSING...' : 'CONFIRM SUPPRESS'}
          </Button>
        </div>
      </div>
    </div>
  );
};

const LeadDetailPage = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const scanId = searchParams.get('scan_id');
  const profileId = searchParams.get('profile_id');
  const fallbackReturnTo = `/leads${scanId ? `?scan_id=${encodeURIComponent(scanId)}` : ''}`;
  const returnTo = safeReturnTo(location.state?.returnTo, fallbackReturnTo);
  const { data, isLoading, isError } = useLeadDetail(id, scanId);
  const { data: scan } = useScanProgress(scanId);
  const isOpportunityScan = Boolean(scan?.status === 'completed' && scan?.opportunity_intent);
  const opportunityQuery = useOpportunityResults(scanId, isOpportunityScan);
  const opportunityCandidate = opportunityQuery.data?.candidates?.find((candidate) => candidate.place_id === id);
  const suppressLead = useSuppressLead();

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [commercialOpen, setCommercialOpen] = useState(false);

  const confirmSuppress = async () => {
    try {
      await suppressLead.mutateAsync({ leadId: data.id, businessName: data.name });
      setIsModalOpen(false);
    } catch {
      // The mutation state is shown beside the suppression control.
    }
  };

  if (isLoading) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '24px', maxWidth: '1000px', margin: '0 auto' }}>
        <div><SkeletonBox height="20px" width="120px" mb="24px" /></div>
        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
          <div><SkeletonBox height="40px" width="300px" mb="8px" /><SkeletonBox height="20px" width="250px" /></div>
          <SkeletonBox height="48px" width="64px" />
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '24px' }}>
          <Card><SkeletonBox height="200px" /></Card>
          <Card><SkeletonBox height="200px" /></Card>
        </div>
        <Card><SkeletonBox height="150px" /></Card>
      </div>
    );
  }

  if (isError && !data) {
    return (
      <div style={{ textAlign: 'center', padding: '64px 0' }}>
        <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px', fontWeight: 'bold', marginBottom: '24px' }}>LEAD NOT FOUND</h1>
        <Button onClick={() => navigate(returnTo)}>BACK TO WORKSPACE</Button>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px', maxWidth: '1000px', margin: '0 auto' }}>
      
      <div>
        <Link to={returnTo} style={{
          display: 'inline-flex', alignItems: 'center', gap: '8px', fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold',
          color: 'var(--black)', textDecoration: 'none', textTransform: 'uppercase'
        }}>
          <ArrowLeft size={16} /> BACK TO WORKSPACE
        </Link>
      </div>

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '16px' }}>
        <div>
          <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px', fontWeight: '800' }}>{data.name}</h1>
          <div style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-mid)', display: 'flex', alignItems: 'center', gap: '8px', marginTop: '4px' }}>
            <span>{data.city}</span>
            {data.rating != null && (
              <>
                <span>&middot;</span>
                <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}><Star size={14} fill="currentColor" color="var(--gold)" /> {data.rating} ({data.reviewCount == null ? 'review count not provided' : `${data.reviewCount} reviews`})</span>
              </>
            )}
            {data.phone && (
              <>
                <span>&middot;</span>
                <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}><Phone size={14} /> {data.phone}</span>
              </>
            )}
          </div>
        </div>
        <div title="Historical discovery signal; it is not a commercial qualification or buying-interest assessment">
          <small>Legacy discovery score · not an opportunity rating</small> <ScoreBadge score={data.score} size="lg" />
        </div>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          {!data.suppressed && <Button type="button" variant="outline" aria-expanded={commercialOpen}
            aria-controls="commercial-workspace-panel" onClick={() => setCommercialOpen(!commercialOpen)}>
            {commercialOpen ? 'CLOSE COMMERCIAL WORKSPACE' : 'COMMERCIAL RESEARCH & PROPOSALS'}
          </Button>}
          {!data.suppressed && <Button type="button" variant="destructive" aria-label="Suppress business" onClick={() => setIsModalOpen(true)} disabled={suppressLead.isPending}>
            SUPPRESS BUSINESS
          </Button>}
        </div>
      </div>

      {data.suppressed ? <Card role="status" aria-label="Suppressed business" style={{ borderColor: 'var(--red)' }}>
        <h2 style={{ marginTop: 0 }}>SUPPRESSED · EXCLUDED FROM ACTIVE LEAD RESULTS</h2>
        <p>This business is suppressed. It is not available for active qualification or research in this view.</p>
        {data.suppression_reason && <p>Recorded reason: {data.suppression_reason}</p>}
        {data.suppressed_at && <small>Suppressed {new Date(data.suppressed_at).toLocaleString()}</small>}
        <Link to="/suppression">MANAGE SUPPRESSION LIST</Link>
      </Card> : <>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '24px' }}>
        
        <Card style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          <div>
            <SectionLabel>CONTACT</SectionLabel>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontFamily: 'var(--font-body)', fontSize: '14px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}><span style={{ color: 'var(--gray-dark)' }}>Phone</span><span style={{ fontFamily: 'var(--font-mono, monospace)' }}>{data.phone || 'Not provided'}</span></div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}><span style={{ color: 'var(--gray-dark)' }}>Email</span><span style={{ color: !data.email ? 'var(--gray-mid)' : 'inherit' }}>{data.email || 'Not observed in inspected website links'}</span></div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}><span style={{ color: 'var(--gray-dark)' }}>Website</span><span style={{ color: !data.website ? 'var(--gray-mid)' : 'inherit' }}>{data.website || (data.website_status === 'absent' ? 'Provider reports no website; absence not independently confirmed' : 'Not provided; status unknown')}</span></div>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: '16px' }}><span style={{ color: 'var(--gray-dark)' }}>Website association</span><span>{humanizeIdentifier(data.website_association_status)}</span></div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}><span style={{ color: 'var(--gray-dark)' }}>Address</span><span style={{ textAlign: 'right' }}>{data.address || 'Not provided'}</span></div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}><span style={{ color: 'var(--gray-dark)' }}>Rating / reviews</span><span>{data.rating == null ? 'Not provided' : `${data.rating} / ${data.reviewCount == null ? 'review count not provided' : `${data.reviewCount} reviews`}`}</span></div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}><span style={{ color: 'var(--gray-dark)' }}>Provider</span><span>{providerLabel(data.source_provider)}</span></div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}><span style={{ color: 'var(--gray-dark)' }}>Category</span><span>{humanizeIdentifier(data.primary_category, 'Not provided')}</span></div>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: '16px' }}><span style={{ color: 'var(--gray-dark)' }}>Operating status</span><span>{data.operating_status === 'open' ? 'Provider reports open' : data.operating_status === 'temporarily_closed' ? 'Provider reports temporarily closed' : 'Unknown in provider data'}</span></div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}><span style={{ color: 'var(--gray-dark)' }}>Verification</span><span>{data.website_inspected_at ? `Website inspected ${new Date(data.website_inspected_at).toLocaleDateString()}` : 'Provider data not independently verified'}</span></div>
            </div>
            <small style={{ display: 'block', marginTop: '8px', color: 'var(--gray-mid)' }}>
              Operating status is a provider snapshot from release {data.source_data_version || 'not recorded'}{data.collected_at ? ` collected ${new Date(data.collected_at).toLocaleDateString()}` : ''}; it may be out of date. Published phone, email and website channels do not imply marketing consent. No contact is sent from this page.
            </small>
          </div>

          <div>
            <SectionLabel>ONLINE PRESENCE</SectionLabel>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontFamily: 'var(--font-body)', fontSize: '14px' }}>
              {data.social && Object.entries(data.social).map(([platform, exists]) => (
                <div key={platform} style={{ display: 'flex', alignItems: 'center', gap: '8px', textTransform: 'capitalize' }}>
                  {exists ? <Check size={16} color="var(--green)" /> : <X size={16} color="var(--red)" />}
                  <span style={{ color: exists ? 'inherit' : 'var(--gray-mid)' }}>{platform}</span>
                </div>
              ))}
            </div>
          </div>

          <div>
            <SectionLabel>TECH STACK</SectionLabel>
            {data.website ? (
              <div style={{ fontFamily: 'var(--font-body)', fontSize: '14px' }}>
                {data.enrichment?.success ? (data.techStack?.join(', ') || 'No technologies detected in this inspection') : 'No discovery-stage technology observations available'}
              </div>
            ) : data.website_status === 'absent' ? (
              <div style={{ display: 'inline-block', padding: '4px 8px', backgroundColor: 'var(--gray-light)', fontFamily: 'var(--font-ui)', fontSize: '12px', color: 'var(--gray-dark)' }}>
                [Provider reports no website]
              </div>
            ) : (
              <div style={{ fontFamily: 'var(--font-body)', fontSize: '14px' }}>
                Website status unknown
              </div>
            )}
          </div>
        </Card>

        <Card style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
        {data.attribution && <div><SectionLabel>DATA ATTRIBUTION</SectionLabel><p style={{ margin: 0, fontFamily: 'var(--font-body)', fontSize: '13px' }}>{data.attribution}</p><small style={{ color: 'var(--gray-mid)' }}>{data.license_id || 'License not provided'} · release {data.source_data_version || 'not provided'}</small></div>}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
            <SectionLabel>LEGACY SCORE BREAKDOWN</SectionLabel>
            <span style={{ fontFamily: 'var(--font-heading)', fontSize: '22px', fontWeight: 'bold' }}>{typeof data.score === 'number' ? `${data.score}/100` : 'Unavailable'}</span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', fontFamily: 'var(--font-ui)', fontSize: '14px' }}>
            {data.scoreBreakdown?.map((item, i) => (
              <div key={i} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--gray-dark)' }}><X size={14} color="var(--red)" /> {item.name || item.rule}</span>
                <span style={{ color: 'var(--gold)', fontFamily: 'var(--font-mono, monospace)', fontWeight: 'bold' }}>+{item.weight ?? item.points} raw points</span>
              </div>
            ))}
            <div style={{ height: '2px', backgroundColor: 'var(--black)', margin: '8px 0' }} />
            <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 'bold', fontSize: '16px' }}>
              <span>NORMALIZED LEGACY SCORE</span><span style={{ color: 'var(--red)' }}>{data.score ?? 'Unavailable'}</span>
            </div>
          </div>

          <div>
            <SectionLabel>HISTORICAL RULE SIGNALS</SectionLabel>
            <div style={{ marginTop: '8px' }}><SignalChip signals={data.signals} /></div>
          </div>
        </Card>

      </div>

      {scanId && isOpportunityScan && <Card>
        <section aria-labelledby="service-research-heading" style={{ display: 'grid', gap: '12px' }}>
          <div>
            <SectionLabel>SERVICE RESEARCH</SectionLabel>
            <h2 id="service-research-heading" style={{ margin: '4px 0' }}>Research summary</h2>
          </div>
          {opportunityQuery.isLoading && <p role="status">Loading this scan's research summary…</p>}
          {opportunityQuery.isError && <p role="alert">The scan research summary is unavailable. Qualification and evidence history remain below.</p>}
          {opportunityCandidate && <>
            <p style={{ margin: 0 }}><strong>Service:</strong> {humanizeIdentifier(opportunityCandidate.service)} · <strong>Research priority:</strong> {opportunityCandidate.research_priority?.label || 'Limited research information'} · <strong>Qualification:</strong> {qualificationStatusLabel(opportunityCandidate.status)}</p>
            <small>{opportunityCandidate.research_priority?.qualification_note}</small>
            <p style={{ margin: 0 }}>{opportunityCandidate.research_priority?.reason}</p>
            <div><strong>Available evidence</strong><ul>{(opportunityCandidate.research_priority?.available_evidence || []).map((item) => <li key={item}>{item}</li>)}</ul></div>
            <div><strong>Still unknown</strong><ul>{(opportunityCandidate.research_priority?.missing_information || []).map((item) => <li key={item}>{item}</li>)}</ul></div>
            {(opportunityCandidate.research_priority?.contradictions || []).length > 0 && <div><strong>Conflicting evidence</strong><ul>{opportunityCandidate.research_priority.contradictions.map((item) => <li key={item}>{item}</li>)}</ul></div>}
            <p style={{ margin: 0 }}><strong>Suggested next research action:</strong> {opportunityCandidate.next_research_action || opportunityCandidate.research_priority?.next_action}</p>
            {opportunityCandidate.research_priority?.audit_failure_explanation && <p role="status" style={{ margin: 0 }}>{opportunityCandidate.research_priority.audit_failure_explanation}</p>}
            <small>Research priority is advisory and is not evidence of need, qualification, or buying intent. Use the evidence history below to add a permitted, sourced observation. No business contact is made here.</small>
          </>}
          {!opportunityQuery.isLoading && !opportunityQuery.isError && !opportunityCandidate && <p role="status">This scan has no research summary for this lead. The current lead evidence remains available below.</p>}
        </section>
      </Card>}
      <LeadQualification lead={data} profileId={profileId} />
      {commercialOpen && <React.Suspense fallback={<Card role="status">Loading commercial workspace…</Card>}>
        <div id="commercial-workspace-panel"><CommercialWorkspacePanel lead={data} /></div>
      </React.Suspense>}
      <ProspectManagementPanel lead={data} />
      <WebsiteInvestigationPanel leadId={data.id} />
      <WebsiteAuditPanel lead={data} />
      </>}

      <Modal 
        isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} onConfirm={confirmSuppress}
        isPending={suppressLead.isPending} title="SUPPRESS LEAD?"
        body={`${data.name} will be hidden from active lead results and excluded from qualification. You can manage the suppression from the suppression list.`}
      />
      {suppressLead.isError && <p role="alert">This business could not be suppressed. Retry the action.</p>}
    </div>
  );
};

export default LeadDetailPage;
