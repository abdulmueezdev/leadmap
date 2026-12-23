import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';

export const useSuppressionList = () => {
  return useQuery({
    queryKey: ['suppression'],
    queryFn: async () => {
      const response = await api.get('/v1/suppression');
      return (response.data.data || []).map((item) => ({
        ...item,
        businessName: item.business_name,
        dateSuppressed: item.created_at,
      }));
    },
    staleTime: 60 * 1000,
    retry: 0,
  });
};

export const useUnsuppressLead = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id) => (await api.delete(`/v1/suppression/${id}`)).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['suppression'] });
      queryClient.invalidateQueries({ queryKey: ['leads'] });
      queryClient.invalidateQueries({ queryKey: ['qualification'] });
    },
  });
};

export const useClearAllSuppressions = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => (await api.delete('/v1/suppression')).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['suppression'] });
      queryClient.invalidateQueries({ queryKey: ['leads'] });
      queryClient.invalidateQueries({ queryKey: ['qualification'] });
    },
  });
};

export const useSuppressLead = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ leadId }) => {
      const response = await api.post('/v1/suppression', { place_id: leadId });
      return response.data.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['leads'] });
      queryClient.invalidateQueries({ queryKey: ['lead'] });
      queryClient.invalidateQueries({ queryKey: ['qualification'] });
      queryClient.invalidateQueries({ queryKey: ['suppression'] });
    },
  });
};
