import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';

export const useRules = () => {
  return useQuery({
    queryKey: ['rules'],
    queryFn: async () => {
      const res = await api.get('/api/rules');
      return res.data.rules;
    },
    staleTime: 5 * 60 * 1000,
  });
};

export const useSaveRules = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (rules) => {
      const res = await api.post('/api/rules', { rules });
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['rules'] });
    },
  });
};
