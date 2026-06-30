import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';
import { MOCK_RULES_DATA } from '../lib/mockData';

export const useRules = () => {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['rules'],
    queryFn: async () => {
      const res = await api.get('/api/rules');
      return res.data.rules;
    },
    staleTime: 5 * 60 * 1000,
    retry: 0,
  });

  const safeData = isError ? MOCK_RULES_DATA.rules : data;

  return {
    data: safeData,
    isLoading: isLoading && !isError,
    isError,
    error,
    refetch
  };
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
