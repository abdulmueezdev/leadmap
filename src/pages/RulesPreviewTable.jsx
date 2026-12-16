import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../lib/api';

const RulesPreviewTable = ({ rules }) => {
  const [debouncedRules, setDebouncedRules] = useState(rules);
  const [isRecalculating, setIsRecalculating] = useState(false);
  const ruleSetId = debouncedRules[0]?.rule_set_id;

  useEffect(() => {
    setIsRecalculating(true);
    const timer = setTimeout(() => {
      setDebouncedRules(rules);
      setIsRecalculating(false);
    }, 300);
    return () => clearTimeout(timer);
  }, [rules]);

  const preview = useQuery({
    queryKey: ['rule-preview', ruleSetId, debouncedRules],
    queryFn: async () => {
      const payload = {
        rules: debouncedRules.map((rule) => ({
          id: rule.id,
          name: rule.name,
          type: rule.type,
          field: rule.field,
          operator: rule.operator,
          value: rule.value,
          weight: rule.weight ?? rule.points ?? 0,
          is_enabled: rule.enabled,
        })),
      };
      return (await api.post(`/v1/rule-sets/${ruleSetId}/preview`, payload)).data.data || [];
    },
    enabled: Boolean(ruleSetId),
    staleTime: 0,
    retry: 0,
  });

  const anyEnabled = debouncedRules.some((rule) => rule.enabled);
  return (
    <div style={{ marginTop: '48px', maxWidth: '720px' }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: '16px', marginBottom: '16px' }}>
        <h2 style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: '500', textTransform: 'uppercase', letterSpacing: '0.1em', margin: 0 }}>PREVIEW</h2>
        <span style={{ fontFamily: 'var(--font-body)', fontSize: '13px', color: 'var(--gray-mid)' }}>
          {isRecalculating || preview.isFetching ? 'Recalculating…' : 'Database preview using these rule values'}
        </span>
      </div>
      {preview.isError ? (
        <div role="alert" style={{ padding: '32px', textAlign: 'center', backgroundColor: 'var(--white)', border: 'var(--border)', color: 'var(--red)' }}>Preview is unavailable. Retry after checking the API connection.</div>
      ) : !anyEnabled ? (
        <div style={{ padding: '32px', textAlign: 'center', backgroundColor: 'var(--white)', border: 'var(--border)', color: 'var(--gray-mid)' }}>Enable at least one rule to see preview.</div>
      ) : preview.isLoading ? (
        <div style={{ padding: '32px', textAlign: 'center', backgroundColor: 'var(--white)', border: 'var(--border)', color: 'var(--gray-mid)' }}>Loading preview data…</div>
      ) : !preview.data?.length ? (
        <div style={{ padding: '32px', textAlign: 'center', backgroundColor: 'var(--white)', border: 'var(--border)', color: 'var(--gray-mid)' }}>No saved leads are available to preview.</div>
      ) : (
        <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
            <thead><tr>
              <th style={{ padding: '12px 16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)' }}>BUSINESS</th>
              <th style={{ padding: '12px 16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)' }}>CURRENT</th>
              <th style={{ padding: '12px 16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)' }}>PREVIEW</th>
              <th style={{ padding: '12px 16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)' }}>MATCHED RULES</th>
            </tr></thead>
            <tbody>{preview.data.map((row) => (
              <tr key={row.place_id} style={{ borderBottom: '1px solid var(--border)', minHeight: '44px' }}>
                <td style={{ padding: '12px 16px', fontWeight: 'bold' }}>{row.name}</td>
                <td style={{ padding: '12px 16px' }}>{row.current_score ?? '—'}</td>
                <td style={{ padding: '12px 16px', fontWeight: 'bold' }}>{row.normalized_score}</td>
                <td style={{ padding: '12px 16px' }}>{(row.fired_rules || []).map((rule) => rule.name).join(', ') || 'None'}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export default RulesPreviewTable;
