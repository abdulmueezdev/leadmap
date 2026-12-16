import { useQuery } from '@tanstack/react-query';
import { api } from '../lib/api';

export const useDashboardStats = () => {
  const query = useQuery({
    queryKey: ['dashboard', 'stats'],
    queryFn: async () => {
      const response = await api.get('/v1/dashboard/stats');
      return response.data.data;
    },
    staleTime: 60 * 1000,
    retry: 0,
  });
  return query;
};

// LeadMap has no sent-email or conversion-event model yet. Empty series keep the
// existing chart shell visible without presenting invented activity.
export const useEmailVelocity = () => ({ data: [], isLoading: false, isError: false, refetch: async () => ({ data: [] }) });
export const useConversionMass = () => ({ data: [], isLoading: false, isError: false, refetch: async () => ({ data: [] }) });
