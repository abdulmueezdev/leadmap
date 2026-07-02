import { useQuery, useMutation } from '@tanstack/react-query';
import { useState, useEffect } from 'react';
import { api } from '../lib/api';
import { MOCK_LEAD_DETAIL } from '../lib/mockData';
import { activeLeads } from '../lib/leadState';


export const useLeads = (filters) => {
  const { scoreMin, scoreMax, signal, scanId, search, page = 1, limit = 50 } = filters;
  const [localActiveLeads, setLocalActiveLeads] = useState(activeLeads);
  
  useEffect(() => {
    setLocalActiveLeads([...activeLeads]);
  }, [activeLeads.length]);
  
  const { data, isLoading, isError, error, refetch } = useQuery({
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
    retry: 0,
  });

  const safeData = isError ? (() => {
    let mockLeads = localActiveLeads;
    
    if (search) {
      const lowerSearch = search.toLowerCase();
      mockLeads = mockLeads.filter(l => 
        l.name.toLowerCase().includes(lowerSearch) || 
        (l.city && l.city.toLowerCase().includes(lowerSearch))
      );
    }
    
    if (scoreMin !== undefined) mockLeads = mockLeads.filter(l => l.score >= scoreMin);
    if (scoreMax !== undefined) mockLeads = mockLeads.filter(l => l.score <= scoreMax);
    
    if (signal && signal !== 'All Signals' && signal !== 'Any Signal') {
      const sigLower = signal.toLowerCase();
      mockLeads = mockLeads.filter(l => l.signals.some(s => s.toLowerCase() === sigLower));
    }

    if (scanId && scanId !== 'All Scans') {
      mockLeads = mockLeads.filter(l => l.scanId === scanId || l.scanName === scanId);
    }

    return {
      total: mockLeads.length,
      page: 1,
      limit: 50,
      leads: mockLeads
    };
  })() : data;

  return {
    data: safeData,
    isLoading: isLoading && !isError,
    isError,
    error,
    refetch
  };
};

export const useLeadDetail = (id) => {
  const { data, isLoading, isError, error, refetch } = useQuery({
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
    retry: 0,
  });

  const safeData = isError ? {
    ...MOCK_LEAD_DETAIL,
    reviewCount: MOCK_LEAD_DETAIL.review_count,
    techStack: MOCK_LEAD_DETAIL.tech_stack,
    scoreBreakdown: MOCK_LEAD_DETAIL.score_breakdown
  } : data;

  return {
    data: safeData,
    isLoading: isLoading && !isError,
    isError,
    error,
    refetch
  };
};

export const useGenerateEmail = () => {
  return useMutation({
    mutationFn: async (leadId) => {
      const res = await api.post(`/api/leads/${leadId}/generate-email`);
      return res.data;
    },
  });
};
