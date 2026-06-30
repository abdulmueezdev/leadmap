import { useQuery } from '@tanstack/react-query';
import { api } from '../lib/api';
import { MOCK_STATS, MOCK_VELOCITY, MOCK_MASS } from '../lib/mockData';

export const useDashboardStats = () => {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['dashboard', 'stats'],
    queryFn: async () => {
      const res = await api.get('/api/dashboard/stats');
      return res.data;
    },
    staleTime: 5 * 60 * 1000,
    retry: 0,
  });

  const safeData = isError ? MOCK_STATS : data;

  return {
    data: safeData,
    isLoading: isLoading && !isError,
    isError,
    error,
    refetch
  };
};

export const useEmailVelocity = (days = 30) => {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['dashboard', 'email-velocity', days],
    queryFn: async () => {
      const res = await api.get(`/api/dashboard/email-velocity?days=${days}`);
      return res.data;
    },
    staleTime: 5 * 60 * 1000,
    retry: 0,
  });

  const safeData = isError ? MOCK_VELOCITY : data;

  return {
    data: safeData,
    isLoading: isLoading && !isError,
    isError,
    error,
    refetch
  };
};

export const useConversionMass = () => {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['dashboard', 'conversion-mass'],
    queryFn: async () => {
      const res = await api.get('/api/dashboard/conversion-mass');
      return res.data;
    },
    staleTime: 5 * 60 * 1000,
    retry: 0,
  });

  const safeData = isError ? MOCK_MASS : data;

  return {
    data: safeData,
    isLoading: isLoading && !isError,
    isError,
    error,
    refetch
  };
};
