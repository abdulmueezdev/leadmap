import React, { useState, useEffect } from 'react';
import { useNavigate, useSearchParams, useLocation, Link } from 'react-router-dom';
import { Search, Download, MoreHorizontal, AlertTriangle } from 'lucide-react';
import { useLeads } from '../hooks/useLeads';
import { humanizeIdentifier, providerLabel } from '../lib/presentation';
import { useSuppressLead } from '../hooks/useSuppression';
import Button from '../components/ui/Button';
import Input from '../components/ui/Input';
import ScoreBadge from '../components/ui/ScoreBadge';
import SignalChip from '../components/ui/SignalChip';
import SkeletonRow from '../components/ui/SkeletonRow';
import EmptyState from '../components/ui/EmptyState';
import { QualificationQueue } from '../components/QualificationPanel';

const DataError = ({ onRetry }) => (
  <div style={{ padding: '64px', textAlign: 'center', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '16px' }}>
    <AlertTriangle size={48} color="var(--red)" />
    <h3 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px', color: 'var(--red)' }}>DATA UNAVAILABLE</h3>
    <Button variant="outline" onClick={onRetry}>RETRY</Button>
  </div>
);

const LeadsPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const location = useLocation();
  const returnTo = `${location.pathname}${location.search}`;
  const urlScanId = searchParams.get('scan_id') || 'All Scans';

  const [searchTerm, setSearchTerm] = useState('');
  const [debouncedTerm, setDebouncedTerm] = useState('');
  const [scoreFilter, setScoreFilter] = useState('All Scores');
  const [signalFilter, setSignalFilter] = useState('Any Signal');
  const [auditFilter, setAuditFilter] = useState('All Audits');
  const [findingFilter, setFindingFilter] = useState('All Findings');
  const [scanFilter, setScanFilter] = useState(urlScanId);
  const [page, setPage] = useState(1);

  const [selectedIds, setSelectedIds] = useState(new Set());
  const [suppressing, setSuppressing] = useState(new Set());
  const [openMenuId, setOpenMenuId] = useState(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedTerm(searchTerm);
      setPage(1); // Reset page on search
    }, 300);
    return () => clearTimeout(timer);
  }, [searchTerm]);

  const filters = {
    search: debouncedTerm,
    scoreMin: scoreFilter === '≥ 75 (High)' ? 75 : scoreFilter === '≥ 50 (Med)' ? 50 : undefined,
    signal: signalFilter !== 'Any Signal' ? signalFilter : undefined,
    websiteAuditStatus: auditFilter === 'All Audits' ? undefined : auditFilter,
    findingCategory: findingFilter === 'All Findings' ? undefined : findingFilter,
    scanId: scanFilter !== 'All Scans' ? scanFilter : undefined,
    page,
    limit: 50,
  };

  const { data, isLoading, isError, refetch } = useLeads(filters);
  const suppressLead = useSuppressLead();

  const activeLeads = data?.leads || [];
  const total = data?.total || 0;

  const toggleSelectAll = (e) => {
    if (e.target.checked) {
      setSelectedIds(new Set(activeLeads.map(l => l.id)));
    } else {
      setSelectedIds(new Set());
    }
  };

  const toggleSelect = (id) => {
    const newSet = new Set(selectedIds);
    if (newSet.has(id)) newSet.delete(id);
    else newSet.add(id);
    setSelectedIds(newSet);
  };

  const handleSuppress = async (id, name) => {
    setSuppressing(prev => new Set([...prev, id]));
    setOpenMenuId(null);
    try {
      await suppressLead.mutateAsync({ leadId: id, businessName: name });
      setSelectedIds(prev => {
        const newSet = new Set(prev);
        newSet.delete(id);
        return newSet;
      });
    } catch {
      alert("Failed to suppress lead.");
      setSuppressing(prev => {
        const newSet = new Set(prev);
        newSet.delete(id);
        return newSet;
      });
    }
  };

  const handleBulkSuppress = async () => {
    const ids = Array.from(selectedIds);
    setSuppressing(prev => new Set([...prev, ...ids]));
    for (const id of ids) {
      const lead = activeLeads.find(l => l.id === id);
      if (lead) {
        try {
          await suppressLead.mutateAsync({ leadId: lead.id, businessName: lead.name });
        } catch {
          console.error("Failed to bulk suppress", id);
        }
      }
    }
    setSelectedIds(new Set());
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px', position: 'relative' }}>
      
      {/* Bulk Action Bar */}
      {selectedIds.size > 0 && (
        <div style={{
          position: 'fixed', bottom: '32px', left: '50%', transform: 'translateX(-50%)',
          backgroundColor: 'var(--black)', color: 'var(--white)', padding: '16px 32px',
          border: 'var(--border)', borderLeft: '4px solid var(--red)', display: 'flex',
          alignItems: 'center', gap: '32px', zIndex: 100, boxShadow: 'var(--shadow)', fontFamily: 'var(--font-ui)',
        }}>
          <span style={{ fontWeight: 'bold' }}>{selectedIds.size} LEADS SELECTED</span>
          <div style={{ display: 'flex', gap: '16px' }}>
            <Button variant="destructive" onClick={handleBulkSuppress}>SUPPRESS</Button>
            <Button variant="outline" onClick={() => setSelectedIds(new Set())}>CANCEL</Button>
          </div>
        </div>
      )}

      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end' }}>
        <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '48px', textTransform: 'uppercase', margin: 0, lineHeight: 1 }}>
          LEAD INTELLIGENCE
        </h1>
      </header>

      <QualificationQueue />

      {/* Filter Bar */}
      <div style={{ 
        display: 'flex', flexWrap: 'wrap', gap: '16px', backgroundColor: 'var(--white)', padding: '16px',
        border: 'var(--border)', alignItems: 'flex-end', position: 'sticky', top: 0, zIndex: 50
      }}>
        <div style={{ flex: 1 }}>
          <Input 
            label="Search" placeholder="Search by name or city..." icon={Search}
            value={searchTerm} onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', minWidth: '150px' }}>
          <label style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold' }}>SCORE</label>
          <select value={scoreFilter} onChange={(e) => { setScoreFilter(e.target.value); setPage(1); }} style={{ height: '44px', border: 'var(--border)', backgroundColor: 'var(--white)', fontFamily: 'var(--font-body)', padding: '0 12px' }}>
            <option>All Scores</option>
            <option>≥ 75 (High)</option>
            <option>≥ 50 (Med)</option>
          </select>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', minWidth: '150px' }}>
          <label style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold' }}>SIGNAL</label>
          <select value={signalFilter} onChange={(e) => { setSignalFilter(e.target.value); setPage(1); }} style={{ height: '44px', border: 'var(--border)', backgroundColor: 'var(--white)', fontFamily: 'var(--font-body)', padding: '0 12px' }}>
            <option>Any Signal</option>
            <option>No Website</option>
            <option>Low Reviews</option>
          </select>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', minWidth: '150px' }}>
          <label style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold' }}>SCAN</label>
          <select value={scanFilter} onChange={(e) => { setScanFilter(e.target.value); setPage(1); }} style={{ height: '44px', border: 'var(--border)', backgroundColor: 'var(--white)', fontFamily: 'var(--font-body)', padding: '0 12px' }}>
            <option>All Scans</option>
            {urlScanId !== 'All Scans' && <option value={urlScanId}>{urlScanId}</option>}
            {urlScanId !== 'All Scans' && <option value={urlScanId}>Current scan · {urlScanId.slice(0, 8)}</option>}
          </select>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', minWidth: '160px' }}>
          <label style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold' }}>WEBSITE AUDIT</label>
          <select value={auditFilter} onChange={(e) => { setAuditFilter(e.target.value); setPage(1); }} style={{ height: '44px', border: 'var(--border)', backgroundColor: 'var(--white)', fontFamily: 'var(--font-body)', padding: '0 12px' }}>
            <option value="All Audits">All Audits</option>
            <option value="not_audited">Not audited</option>
            <option value="pending">Pending</option>
            <option value="running">Running</option>
            <option value="completed">Completed</option>
            <option value="partial">Partial</option>
            <option value="failed">Failed</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', minWidth: '170px' }}>
          <label style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold' }}>LATEST FINDING AREA</label>
          <select value={findingFilter} onChange={(e) => { setFindingFilter(e.target.value); setPage(1); }} style={{ height: '44px', border: 'var(--border)', backgroundColor: 'var(--white)', fontFamily: 'var(--font-body)', padding: '0 12px' }}>
            <option value="All Findings">All Findings</option>
            <option value="availability">Reliability</option>
            <option value="website_identity">Website identity</option>
            <option value="mobile">Mobile usability</option>
            <option value="performance">Performance</option>
            <option value="technical_seo">Technical SEO</option>
            <option value="conversion_capabilities">Conversion capabilities</option>
            <option value="technology">Technologies</option>
          </select>
        </div>
        <Button variant="outline" style={{ display: 'flex', gap: '8px', height: '44px' }}>
          <Download size={18} /> EXPORT CSV
        </Button>
      </div>

      {/* Data Table */}
      <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', overflowX: 'auto' }}>
        <style>
          {`
            table { width: 100%; border-collapse: collapse; text-align: left; }
            th { 
              font-family: var(--font-ui); font-size: 12px; font-weight: bold; 
              padding: 16px; border-bottom: var(--border); text-transform: uppercase;
              background-color: var(--gray-light);
            }
            td { 
              padding: 0 16px; height: 52px; border-bottom: 1px solid var(--border); 
              font-family: var(--font-body); font-size: 14px;
            }
            tr:nth-child(even) { background-color: #FAFAFA; }
            tr:hover { background-color: var(--gray-light); }
            .suppressing td {
              padding-top: 0; padding-bottom: 0; height: 0; opacity: 0;
              transition: all 0.3s ease-out; border-bottom: none;
            }
            .lead-link {
              font-family: var(--font-body);
              font-size: 14px;
              font-weight: 500;
              color: var(--black);
              text-decoration: none;
              cursor: pointer;
            }
            .lead-link:hover {
              text-decoration: underline;
            }
            @keyframes pulse {
              0%, 100% { opacity: 1; }
              50% { opacity: .5; }
            }
          `}
        </style>
        
        {isError && activeLeads.length === 0 ? (
          <DataError onRetry={refetch} />
        ) : isLoading && !isError ? (
          <table>
            <thead>
              <tr>
                <th style={{ width: '40px' }}><input type="checkbox" disabled /></th>
                <th>Business Name</th><th>City</th><th>Rating</th><th>Reviews</th><th>Legacy score</th><th>Signals</th><th style={{ width: '60px' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {Array(10).fill(0).map((_, i) => (
                <tr key={i}>
                  <td colSpan={8} style={{ padding: '16px' }}>
                    <SkeletonRow />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : activeLeads.length === 0 ? (
          <EmptyState 
            title="NO LEADS FOUND"
            message="Adjust your filters or run a new scan."
            actionText="RUN A DISCOVER SCAN →"
            onAction={() => navigate('/discover')}
          />
        ) : (
          <table>
            <thead>
              <tr>
                <th style={{ width: '40px' }}>
                  <input 
                    type="checkbox" 
                    checked={selectedIds.size === activeLeads.length && activeLeads.length > 0} 
                    onChange={toggleSelectAll} 
                  />
                </th>
                <th>Business Name</th>
                <th>City</th>
                <th>Rating</th>
                <th>Reviews</th>
                <th>Legacy score</th>
                <th>Signals</th>
                <th style={{ width: '60px', textAlign: 'center' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {activeLeads.map(lead => (
                <tr key={lead.id} className={suppressing.has(lead.id) ? 'suppressing' : ''}>
                  <td>
                    <input 
                      type="checkbox" 
                      checked={selectedIds.has(lead.id)} 
                      onChange={() => toggleSelect(lead.id)}
                    />
                  </td>
                  <td>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: suppressing.has(lead.id) ? 0 : '100%', display: 'flex', flexDirection: 'column', alignItems: 'flex-start', justifyContent: 'center' }}>
                      <Link 
                        to={`/leads/${lead.id}${scanFilter !== 'All Scans' ? `?scan_id=${encodeURIComponent(scanFilter)}` : ''}`}
                        state={{ returnTo }}
                        className="lead-link"
                      >
                        {lead.name}
                      </Link>
                      <small style={{ color: 'var(--gray-mid)', whiteSpace: 'nowrap' }}>{providerLabel(lead.source_provider)} · {humanizeIdentifier(lead.primary_category, 'Category unknown')}</small>
                      <small style={{ color: 'var(--gray-mid)', whiteSpace: 'nowrap' }}>Website audit: {humanizeIdentifier(lead.website_audit_status, 'Not audited')}</small>
                    </div>
                  </td>
                  <td>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: suppressing.has(lead.id) ? 0 : '100%', display: 'flex', alignItems: 'center' }}>
                      {lead.city}
                    </div>
                  </td>
                  <td style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: lead.rating && lead.rating < 4.0 ? 'var(--gold)' : 'var(--black)' }}>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: suppressing.has(lead.id) ? 0 : '100%', display: 'flex', alignItems: 'center' }}>
                      {lead.rating != null ? `${lead.rating} ★` : 'Not provided'}
                    </div>
                  </td>
                  <td style={{ fontFamily: 'var(--font-heading)', fontSize: '14px', fontWeight: 'bold' }}>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: suppressing.has(lead.id) ? 0 : '100%', display: 'flex', alignItems: 'center' }}>
                      {lead.reviewCount ?? 'Not provided'}
                    </div>
                  </td>
                  <td>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', display: 'flex', alignItems: 'center', height: suppressing.has(lead.id) ? 0 : '100%' }}>
                      <ScoreBadge score={lead.score} />
                    </div>
                  </td>
                  <td>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: suppressing.has(lead.id) ? 0 : '100%', display: 'flex', alignItems: 'center' }}>
                      <SignalChip signals={lead.signals} />
                    </div>
                  </td>
                  <td style={{ position: 'relative', textAlign: 'center' }}>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: suppressing.has(lead.id) ? 0 : '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                      <button 
                        type="button"
                        aria-label={`Actions for ${lead.name}`}
                        aria-haspopup="menu"
                        aria-expanded={openMenuId === lead.id}
                        style={{ background: 'none', border: 'none', cursor: 'pointer', padding: '8px' }}
                        onClick={() => setOpenMenuId(openMenuId === lead.id ? null : lead.id)}
                      >
                        <MoreHorizontal size={20} />
                      </button>
                      {openMenuId === lead.id && (
                        <>
                          <div style={{ position: 'fixed', inset: 0, zIndex: 9 }} onClick={() => setOpenMenuId(null)} />
                          <div role="menu" aria-label={`Actions for ${lead.name}`} onKeyDown={(event) => {
                            if (event.key === 'Escape') {
                              setOpenMenuId(null);
                              event.currentTarget.parentElement?.querySelector('button[aria-haspopup="menu"]')?.focus();
                            }
                          }} style={{
                            position: 'absolute', right: '40px', top: '10px', backgroundColor: 'var(--white)', border: 'var(--border)', boxShadow: 'var(--shadow)', zIndex: 10, display: 'flex', flexDirection: 'column', width: '170px'
                          }}>
                            <button type="button" role="menuitem" onClick={() => navigate(`/leads/${lead.id}${scanFilter !== 'All Scans' ? `?scan_id=${encodeURIComponent(scanFilter)}` : ''}`, { state: { returnTo } })} style={{ padding: '12px', border: 'none', background: 'none', textAlign: 'left', fontFamily: 'var(--font-ui)', fontSize: '12px', cursor: 'pointer', borderBottom: '1px solid var(--border)' }}>View details</button>
                            <button type="button" role="menuitem" onClick={() => handleSuppress(lead.id, lead.name)} style={{ padding: '12px', border: 'none', background: 'none', textAlign: 'left', fontFamily: 'var(--font-ui)', fontSize: '12px', cursor: 'pointer', color: 'var(--red)', fontWeight: 'bold' }}>Suppress lead</button>
                          </div>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Pagination */}
      {!isLoading && total > 0 && (
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontFamily: 'var(--font-ui)', fontSize: '14px', color: 'var(--gray-dark)' }}>Showing {activeLeads.length} of {total} leads</span>
          <div style={{ display: 'flex', gap: '8px' }}>
            <Button variant="outline" disabled={page === 1} onClick={() => setPage(p => Math.max(1, p - 1))}>PREV</Button>
            <Button variant="outline" disabled={page * 50 >= total} onClick={() => setPage(p => p + 1)}>NEXT</Button>
          </div>
        </div>
      )}
    </div>
  );
};

export default LeadsPage;
