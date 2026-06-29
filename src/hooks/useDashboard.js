import { useQuery } from '@tanstack/react-query';
import { api } from '../lib/api';

export const useDashboardStats = () => {
  return useQuery({
    queryKey: ['dashboard', 'stats'],
    queryFn: async () => {
      const res = await api.get('/api/dashboard/stats');
      return res.data;
    },
    staleTime: 5 * 60 * 1000,
  });
};

export const useEmailVelocity = (days = 30) => {
  return useQuery({
    queryKey: ['dashboard', 'email-velocity', days],
    queryFn: async () => {
      const res = await api.get(`/api/dashboard/email-velocity?days=${days}`);
      return res.data;
    },
    staleTime: 5 * 60 * 1000,
  });
};

export const useConversionMass = () => {
  return useQuery({
    queryKey: ['dashboard', 'conversion-mass'],
    queryFn: async () => {
      const res = await api.get('/api/dashboard/conversion-mass');
      return res.data;
    },
    staleTime: 5 * 60 * 1000,
  });
};
