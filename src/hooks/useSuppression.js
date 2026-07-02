import { useMemo, useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';
import { activeSuppressions, suppressLead } from '../lib/leadState';


export const useSuppressionList = () => {
  const [localSuppressions, setLocalSuppressions] = useState(activeSuppressions);
  
  useEffect(() => {
    setLocalSuppressions([...activeSuppressions]);
  }, [activeSuppressions.length]);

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
    return isError ? localSuppressions.map(s => ({
      ...s,
      businessName: s.business_name || s.businessName,
      dateSuppressed: s.date_suppressed || s.dateSuppressed
    })) : data;
  }, [isError, data, localSuppressions]);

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
      const suppressed = suppressLead(leadId, 'Manually suppressed');

      try {
        const res = await api.post('/api/suppression', { lead_id: leadId, business_name: businessName });
        return res.data;
      } catch (err) {
        if (suppressed) {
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
