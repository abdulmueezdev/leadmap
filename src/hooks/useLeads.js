import { useQuery, useMutation } from '@tanstack/react-query';
import { api } from '../lib/api';

const mapLead = (lead) => ({
  ...lead,
  reviewCount: lead.review_count ?? lead.user_ratings_total,
  signals: (lead.fired_rules || []).map((rule) => rule.name).filter(Boolean),
  scoreBreakdown: lead.fired_rules || [],
});

export const useLeads = (filters = {}) => {
  const { scoreMin, scoreMax, signal, scanId, search, websiteAuditStatus, findingCategory, page = 1, limit = 50 } = filters;
  const query = useQuery({
    queryKey: ['leads', filters],
    queryFn: async () => {
      const params = new URLSearchParams();
      if (scoreMin !== undefined) params.set('score_min', String(scoreMin));
      if (scoreMax !== undefined) params.set('score_max', String(scoreMax));
      if (signal && signal !== 'Any Signal') params.set('signal', signal === 'Low Reviews' ? 'Low Review Count' : signal);
      if (scanId && scanId !== 'All Scans') params.set('scan_id', scanId);
      if (search) params.set('search', search);
      if (websiteAuditStatus) params.set('website_audit_status', websiteAuditStatus);
      if (findingCategory) params.set('finding_category', findingCategory);
      params.set('offset', String(Math.max(0, (page - 1) * limit)));
      params.set('limit', String(limit));
      const response = await api.get(`/v1/leads?${params.toString()}`);
      const body = response.data;
      return {
        total: body.meta?.total ?? 0,
        page,
        limit,
        leads: (body.data || []).map(mapLead),
      };
    },
    staleTime: 60 * 1000,
    retry: 0,
  });
  return { ...query, data: query.data };
};

export const useLeadDetail = (id, scanId) => {
  const query = useQuery({
    queryKey: ['lead', id, scanId],
    queryFn: async () => {
      const params = scanId ? `?scan_id=${encodeURIComponent(scanId)}` : '';
      const response = await api.get(`/v1/leads/${id}${params}`);
      const lead = response.data.data;
      const enrichment = lead.enrichment || {};
      const techStack = Object.entries(enrichment.tech_stack || {}).filter(([, active]) => active).map(([name]) => name);
      return {
        ...lead,
        address: lead.formatted_address,
        reviewCount: lead.user_ratings_total,
        email: enrichment.emails_found?.[0] || null,
        social: Object.fromEntries((enrichment.social_links || []).map((url) => {
          const host = String(url).match(/^https?:\/\/(?:www\.)?([^/]+)/i)?.[1] || 'unknown';
          return [host.split('.')[0], true];
        })),
        techStack,
        scoreBreakdown: lead.fired_rules || [],
        signals: (lead.fired_rules || []).map((rule) => rule.name).filter(Boolean),
      };
    },
    enabled: Boolean(id),
    staleTime: 2 * 60 * 1000,
    retry: 0,
  });
  return { ...query, data: query.data };
};

export const useGenerateEmail = () => {
  return useMutation({
    mutationFn: async (leadId) => {
      const response = await api.post(`/v1/leads/${leadId}/outreach-draft`);
      return response.data.data;
    },
  });
};
