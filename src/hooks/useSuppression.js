import { useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';
import { MOCK_SUPPRESSION_DATA, MOCK_LEADS_DATA } from '../lib/mockData';

export const useSuppressionList = () => {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['suppression'],
    queryFn: async () => {
      const res = await api.get('/api/suppression');
      // map backend snake_case to frontend camelCase
      return res.data.suppressions.map(s => ({
        ...s,
        businessName: s.business_name,
        dateSuppressed: s.date_suppressed
      }));
    },
    staleTime: 60 * 1000,
    retry: 0,
  });

  const safeData = useMemo(() => {
    return isError ? MOCK_SUPPRESSION_DATA.suppressions.map(s => ({
      ...s,
      businessName: s.business_name,
      dateSuppressed: s.date_suppressed
    })) : data;
  }, [isError, data]);

  return {
    data: safeData,
    isLoading: isLoading && !isError,
    isError,
    error,
    refetch
  };
};

export const useUnsuppressLead = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id) => {
      const res = await api.delete(`/api/suppression/${id}`);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['suppression'] });
      queryClient.invalidateQueries({ queryKey: ['leads'] });
    },
  });
};

export const useClearAllSuppressions = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const res = await api.delete('/api/suppression');
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['suppression'] });
      queryClient.invalidateQueries({ queryKey: ['leads'] });
    },
  });
};

export const useSuppressLead = () => {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: async ({ leadId, businessName }) => {
      const leadIndex = MOCK_LEADS_DATA.leads.findIndex(l => l.id === leadId);
      if (leadIndex > -1) {
        const lead = MOCK_LEADS_DATA.leads[leadIndex];
        MOCK_LEADS_DATA.leads.splice(leadIndex, 1);
        MOCK_SUPPRESSION_DATA.suppressions.push({
          id: `supp-${Date.now()}`,
          business_name: businessName || lead.name,
          date_suppressed: new Date().toISOString(),
          reason: 'Manually suppressed',
          google_place_id: `mock_place_${leadId}`,
        });
      }

      try {
        const res = await api.post('/api/suppression', { lead_id: leadId, business_name: businessName });
        return res.data;
      } catch (err) {
        if (leadIndex > -1) {
          return { success: true, mock: true };
        }
        throw err;
      }
    },
    onSuccess: () => {
      // Invalidate leads cache so suppressed lead disappears
      queryClient.invalidateQueries({ queryKey: ['leads'] });
      queryClient.invalidateQueries({ queryKey: ['suppression'] });
    },
  });
};
