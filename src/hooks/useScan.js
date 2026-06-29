import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';

export const useStartScan = () => {
  return useMutation({
    mutationFn: async ({ niche, city, useMockData }) => {
      const res = await api.post('/api/scan', { niche, city, useMockData });
      return res.data; // { jobId }
    },
  });
};

export const useScanProgress = (jobId) => {
  return useQuery({
    queryKey: ['scan', 'progress', jobId],
    queryFn: async () => {
      const res = await api.get(`/api/scan/${jobId}/progress`);
      return res.data;
    },
    enabled: !!jobId,
    refetchInterval: (data) => {
      if (data?.status === 'complete' || data?.status === 'failed' || data?.status === 'cancelled') {
        return false;
      }
      return 1500; // 1.5 seconds
    },
  });
};

export const useCancelScan = () => {
  return useMutation({
    mutationFn: async (jobId) => {
      const res = await api.post(`/api/scan/${jobId}/cancel`);
      return res.data;
    },
  });
};
