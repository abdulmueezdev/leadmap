import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';

const TERMINAL = new Set(['completed', 'failed', 'cancelled']);

export const useStartScan = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ niche, city, useMockData = false, maxResults = 20, provider = 'google_places', category = null, locationId = null, opportunity = null }) => {
      const response = await api.post('/v1/scans', {
        query: niche,
        city,
        max_results: maxResults,
        mock_data_mode: useMockData,
        provider,
        category,
        location_id: locationId,
        opportunity,
      });
      return response.data.data;
    },
    onSuccess: (scan) => {
      queryClient.setQueryData(['scan', 'progress', scan.id], scan);
      queryClient.invalidateQueries({ queryKey: ['scans'] });
    },
  });
};

export const useOpportunityResults = (scanId, enabled = true) => useQuery({
  queryKey: ['scan', 'opportunity-results', scanId],
  queryFn: async () => (await api.get(`/v1/scans/${scanId}/opportunity-results`)).data.data,
  enabled: Boolean(scanId && enabled),
  retry: 0,
});

export const useDiscoveryOptions = () => useQuery({
  queryKey: ['discovery', 'options'],
  queryFn: async () => (await api.get('/v1/discovery/options')).data.data,
  staleTime: 5 * 60 * 1000,
  retry: 0,
});

export const useScanHistory = () => useQuery({
  queryKey: ['scans'],
  queryFn: async () => (await api.get('/v1/scans?limit=10')).data.data || [],
  staleTime: 15 * 1000,
  retry: 0,
});

export const useScanProgress = (scanId) => {
  return useQuery({
    queryKey: ['scan', 'progress', scanId],
    queryFn: async () => {
      const response = await api.get(`/v1/scans/${scanId}`);
      return response.data.data;
    },
    enabled: Boolean(scanId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && TERMINAL.has(status) ? false : 1500;
    },
    retry: 1,
  });
};

export const useCancelScan = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (scanId) => {
      const response = await api.post(`/v1/scans/${scanId}/cancel`);
      return response.data.data;
    },
    onSuccess: (scan) => {
      queryClient.setQueryData(['scan', 'progress', scan.id], scan);
      queryClient.invalidateQueries({ queryKey: ['leads'] });
    },
  });
};
