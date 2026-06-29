import { useQuery, useMutation } from '@tanstack/react-query';
import { api } from '../lib/api';

export const useLeads = (filters) => {
  const { scoreMin, scoreMax, signal, scanId, search, page = 1, limit = 50 } = filters;
  
  return useQuery({
    queryKey: ['leads', filters],
    queryFn: async () => {
      const params = new URLSearchParams();
      if (scoreMin) params.append('score_min', scoreMin);
      if (scoreMax) params.append('score_max', scoreMax);
      if (signal && signal !== 'All Signals') params.append('signal', signal);
      if (scanId && scanId !== 'All Scans') params.append('scan_id', scanId);
      if (search) params.append('search', search);
      params.append('page', page);
      params.append('limit', limit);
      
      const res = await api.get(`/api/leads?${params.toString()}`);
      // map backend snake_case to frontend camelCase
      const mappedLeads = res.data.leads.map(lead => ({
        ...lead,
        reviewCount: lead.review_count,
        techStack: lead.tech_stack,
        scoreBreakdown: lead.score_breakdown
      }));
      return {
        ...res.data,
        leads: mappedLeads
      };
    },
    staleTime: 60 * 1000,
  });
};

export const useLeadDetail = (id) => {
  return useQuery({
    queryKey: ['lead', id],
    queryFn: async () => {
      const res = await api.get(`/api/leads/${id}`);
      return {
        ...res.data,
        reviewCount: res.data.review_count,
        techStack: res.data.tech_stack,
        scoreBreakdown: res.data.score_breakdown
      };
    },
    enabled: !!id,
    staleTime: 2 * 60 * 1000,
  });
};

export const useGenerateEmail = () => {
  return useMutation({
    mutationFn: async (leadId) => {
      const res = await api.post(`/api/leads/${leadId}/generate-email`);
      return res.data;
    },
  });
};
