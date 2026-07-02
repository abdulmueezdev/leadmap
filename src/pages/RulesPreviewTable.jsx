import React, { useState, useEffect, useMemo } from 'react';
import { useLeads } from '../hooks/useLeads';

const RulesPreviewTable = ({ rules }) => {
  const { data: leadsData, isLoading: leadsLoading } = useLeads({}); 
  const leads = leadsData?.leads || [];

  const [debouncedRules, setDebouncedRules] = useState(rules);
  const [isRecalculating, setIsRecalculating] = useState(false);

  useEffect(() => {
    setIsRecalculating(true);
    const timer = setTimeout(() => {
      setDebouncedRules(rules);
      setIsRecalculating(false);
    }, 300);
    return () => clearTimeout(timer);
  }, [rules]);

  // Map signals to rule IDs roughly
  const signalToRuleMap = {
    'Missing Website': 'no-website',
    'No Website': 'no-website',
    'Low Rating': 'low-rating',
    'Low Reviews': 'low-reviews',
    'No Contact Form': 'no-contact-form'
  };

  const previewData = useMemo(() => {
    if (!leads) return [];
    return leads.slice(0, 5).map(lead => {
      let newScore = 40; // base score for mock
      let hasMatchingRules = false;
      
      lead.signals.forEach(sig => {
        const mappedRuleId = signalToRuleMap[sig];
        const activeRule = debouncedRules.find(r => r.id === mappedRuleId && r.enabled);
        if (activeRule) {
          newScore += activeRule.weight;
          hasMatchingRules = true;
        }
      });
      // Cap at 100
      newScore = Math.min(newScore, 100);
      
      // If none match, mock it so there is some variance or just use newScore
      if (!hasMatchingRules && debouncedRules.some(r => r.enabled)) {
         newScore = lead.score; 
      }

      return {
        ...lead,
        newScore,
        delta: newScore - lead.score
      };
    });
  }, [debouncedRules, leads]);

  const anyEnabled = debouncedRules.some(r => r.enabled);

  if (leadsLoading) {
    return (
      <div style={{ marginTop: '48px', maxWidth: '720px', padding: '32px', textAlign: 'center', backgroundColor: 'var(--white)', border: 'var(--border)', color: 'var(--gray-mid)', fontFamily: 'var(--font-body)', fontSize: '14px' }}>
        Loading preview data...
      </div>
    );
  }

  return (
    <div style={{ marginTop: '48px', maxWidth: '720px' }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: '16px', marginBottom: '16px' }}>
        <h2 style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: '500', textTransform: 'uppercase', letterSpacing: '0.1em', margin: 0 }}>
          PREVIEW
        </h2>
        <span style={{ fontFamily: 'var(--font-body)', fontSize: '13px', color: 'var(--gray-mid)' }}>
          {isRecalculating ? 'Recalculating...' : 'How current weights would score your leads'}
        </span>
      </div>

      {!anyEnabled ? (
        <div style={{ padding: '32px', textAlign: 'center', backgroundColor: 'var(--white)', border: 'var(--border)', color: 'var(--gray-mid)', fontFamily: 'var(--font-body)', fontSize: '14px' }}>
          Enable at least one rule to see preview.
        </div>
      ) : (
        <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
            <thead>
              <tr>
                <th style={{ padding: '12px 16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)', fontFamily: 'var(--font-ui)', fontSize: '12px', textTransform: 'uppercase' }}>Business Name</th>
                <th style={{ padding: '12px 16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)', fontFamily: 'var(--font-ui)', fontSize: '12px', textTransform: 'uppercase' }}>Current Score</th>
                <th style={{ padding: '12px 16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)', fontFamily: 'var(--font-ui)', fontSize: '12px', textTransform: 'uppercase' }}>New Score</th>
                <th style={{ padding: '12px 16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)', fontFamily: 'var(--font-ui)', fontSize: '12px', textTransform: 'uppercase' }}>Delta</th>
              </tr>
            </thead>
            <tbody>
              {previewData.map(lead => (
                <tr key={lead.id} style={{ borderBottom: '1px solid var(--border)', height: '44px' }}>
                  <td style={{ padding: '0 16px', fontFamily: 'var(--font-body)', fontSize: '14px', fontWeight: 'bold' }}>{lead.name}</td>
                  <td style={{ padding: '0 16px', fontFamily: 'var(--font-heading)', fontSize: '16px' }}>{lead.score}</td>
                  <td style={{ padding: '0 16px', fontFamily: 'var(--font-heading)', fontSize: '16px', fontWeight: 'bold' }}>{lead.newScore}</td>
                  <td style={{ padding: '0 16px', fontFamily: 'var(--font-ui)', fontSize: '14px', fontWeight: 'bold' }}>
                    {lead.delta > 0 && <span style={{ color: 'var(--green)' }}>↑ {lead.delta}</span>}
                    {lead.delta < 0 && <span style={{ color: 'var(--red)' }}>↓ {Math.abs(lead.delta)}</span>}
                    {lead.delta === 0 && <span style={{ color: 'var(--gray-mid)' }}>—</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export default RulesPreviewTable;
