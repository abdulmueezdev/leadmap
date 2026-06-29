import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { Search, Download, MoreHorizontal, Compass } from 'lucide-react';
import { useLeads } from '../hooks/useLeads';
import Button from '../components/ui/Button';
import Input from '../components/ui/Input';
import ScoreBadge from '../components/ui/ScoreBadge';
import SignalChip from '../components/ui/SignalChip';

const LeadsPage = () => {
  const navigate = useNavigate();
  const [searchTerm, setSearchTerm] = useState('');
  const [debouncedTerm, setDebouncedTerm] = useState('');
  
  const [selectedIds, setSelectedIds] = useState(new Set());
  const [suppressing, setSuppressing] = useState(new Set());
  const [suppressed, setSuppressed] = useState(new Set());
  const [openMenuId, setOpenMenuId] = useState(null);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedTerm(searchTerm), 300);
    return () => clearTimeout(timer);
  }, [searchTerm]);

  const { data, isLoading } = useLeads(debouncedTerm);

  const activeLeads = data.filter(l => !suppressed.has(l.id));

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

  const handleSuppress = (id) => {
    setSuppressing(prev => new Set([...prev, id]));
    setOpenMenuId(null);
    setTimeout(() => {
      setSuppressed(prev => new Set([...prev, id]));
      setSelectedIds(prev => {
        const newSet = new Set(prev);
        newSet.delete(id);
        return newSet;
      });
    }, 300);
  };

  const handleBulkSuppress = () => {
    const ids = Array.from(selectedIds);
    setSuppressing(prev => new Set([...prev, ...ids]));
    setTimeout(() => {
      setSuppressed(prev => new Set([...prev, ...ids]));
      setSelectedIds(new Set());
    }, 300);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px', position: 'relative' }}>
      
      {/* Bulk Action Bar */}
      {selectedIds.size > 0 && (
        <div style={{
          position: 'fixed',
          bottom: '32px',
          left: '50%',
          transform: 'translateX(-50%)',
          backgroundColor: 'var(--black)',
          color: 'var(--white)',
          padding: '16px 32px',
          border: 'var(--border)',
          borderLeft: '4px solid var(--red)',
          display: 'flex',
          alignItems: 'center',
          gap: '32px',
          zIndex: 100,
          boxShadow: 'var(--shadow)',
          fontFamily: 'var(--font-ui)',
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

      {/* Filter Bar */}
      <div style={{ 
        display: 'flex', 
        gap: '16px', 
        backgroundColor: 'var(--white)', 
        padding: '16px', 
        border: 'var(--border)',
        alignItems: 'flex-end',
        position: 'sticky',
        top: 0,
        zIndex: 50
      }}>
        <div style={{ flex: 1 }}>
          <Input 
            label="Search" 
            placeholder="Search by name or city..." 
            icon={Search}
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', minWidth: '150px' }}>
          <label style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold' }}>SCORE</label>
          <select style={{ height: '44px', border: 'var(--border)', backgroundColor: 'var(--white)', fontFamily: 'var(--font-body)', padding: '0 12px' }}>
            <option>All Scores</option>
            <option>&ge; 75 (High)</option>
            <option>&ge; 50 (Med)</option>
          </select>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', minWidth: '150px' }}>
          <label style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold' }}>SIGNAL</label>
          <select style={{ height: '44px', border: 'var(--border)', backgroundColor: 'var(--white)', fontFamily: 'var(--font-body)', padding: '0 12px' }}>
            <option>Any Signal</option>
            <option>No Website</option>
            <option>Low Reviews</option>
          </select>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', minWidth: '150px' }}>
          <label style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold' }}>SCAN</label>
          <select style={{ height: '44px', border: 'var(--border)', backgroundColor: 'var(--white)', fontFamily: 'var(--font-body)', padding: '0 12px' }}>
            <option>All Scans</option>
            <option>Scan-1</option>
            <option>Scan-2</option>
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
              padding: 0 16px; 
              height: 52px;
              border-bottom: 1px solid var(--border); 
              font-family: var(--font-body); font-size: 14px;
            }
            tr:nth-child(even) { background-color: #FAFAFA; }
            tr:hover { background-color: var(--gray-light); }
            .suppressing td {
              padding-top: 0; padding-bottom: 0; height: 0; opacity: 0;
              transition: all 0.3s ease-out;
              border-bottom: none;
            }
          `}
        </style>
        
        {isLoading ? (
          <div style={{ padding: '64px', textAlign: 'center', fontFamily: 'var(--font-ui)' }}>LOADING...</div>
        ) : activeLeads.length === 0 ? (
          <div style={{ padding: '64px', textAlign: 'center', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '16px' }}>
            <Compass size={48} color="var(--gray-mid)" />
            <h3 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px' }}>NO LEADS FOUND</h3>
            <Button onClick={() => navigate('/discover')}>RUN A DISCOVER SCAN</Button>
          </div>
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
                <th>Score</th>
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
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: suppressing.has(lead.id) ? 0 : '100%', display: 'flex', alignItems: 'center' }}>
                      <Link 
                        to={`/leads/${lead.id}`}
                        style={{ 
                          fontFamily: 'var(--font-body)', 
                          fontSize: '14px', 
                          fontWeight: '500', 
                          color: 'var(--black)',
                          textDecoration: 'none'
                        }}
                        onMouseEnter={(e) => e.target.style.textDecoration = 'underline'}
                        onMouseLeave={(e) => e.target.style.textDecoration = 'none'}
                      >
                        {lead.name}
                      </Link>
                    </div>
                  </td>
                  <td>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: suppressing.has(lead.id) ? 0 : '100%', display: 'flex', alignItems: 'center' }}>
                      {lead.city}
                    </div>
                  </td>
                  <td style={{ 
                    fontFamily: 'var(--font-body)', 
                    fontSize: '14px',
                    color: lead.rating < 4.0 ? 'var(--gold)' : 'var(--black)'
                  }}>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: suppressing.has(lead.id) ? 0 : '100%', display: 'flex', alignItems: 'center' }}>
                      {lead.rating} ★
                    </div>
                  </td>
                  <td style={{ 
                    fontFamily: 'var(--font-heading)', 
                    fontSize: '14px',
                    fontWeight: 'bold'
                  }}>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: suppressing.has(lead.id) ? 0 : '100%', display: 'flex', alignItems: 'center' }}>
                      {lead.reviews}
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
                        style={{ background: 'none', border: 'none', cursor: 'pointer', padding: '8px' }}
                        onClick={() => setOpenMenuId(openMenuId === lead.id ? null : lead.id)}
                      >
                        <MoreHorizontal size={20} />
                      </button>
                      {openMenuId === lead.id && (
                        <>
                          <div 
                            style={{ position: 'fixed', inset: 0, zIndex: 9 }} 
                            onClick={() => setOpenMenuId(null)}
                          />
                          <div style={{
                            position: 'absolute', right: '40px', top: '10px', backgroundColor: 'var(--white)', border: 'var(--border)', boxShadow: 'var(--shadow)', zIndex: 10, display: 'flex', flexDirection: 'column', width: '150px'
                          }}>
                            <button onClick={() => navigate(`/leads/${lead.id}`)} style={{ padding: '12px', border: 'none', background: 'none', textAlign: 'left', fontFamily: 'var(--font-ui)', fontSize: '12px', cursor: 'pointer', borderBottom: '1px solid var(--border)' }}>View Detail</button>
                            <button style={{ padding: '12px', border: 'none', background: 'none', textAlign: 'left', fontFamily: 'var(--font-ui)', fontSize: '12px', cursor: 'pointer', borderBottom: '1px solid var(--border)' }}>Copy Email Draft</button>
                            <button onClick={() => handleSuppress(lead.id)} style={{ padding: '12px', border: 'none', background: 'none', textAlign: 'left', fontFamily: 'var(--font-ui)', fontSize: '12px', cursor: 'pointer', color: 'var(--red)', fontWeight: 'bold' }}>Suppress Lead</button>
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
      {!isLoading && activeLeads.length > 0 && (
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontFamily: 'var(--font-ui)', fontSize: '14px', color: 'var(--gray-dark)' }}>Showing {activeLeads.length} of {activeLeads.length} leads</span>
          <div style={{ display: 'flex', gap: '8px' }}>
            <Button variant="outline">PREV</Button>
            <Button variant="outline">NEXT</Button>
          </div>
        </div>
      )}
    </div>
  );
};

export default LeadsPage;
