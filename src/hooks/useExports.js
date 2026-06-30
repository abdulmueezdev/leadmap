import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';
import { MOCK_EXPORTS_DATA } from '../lib/mockData';

export const useExports = () => {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['exports'],
    queryFn: async () => {
      const res = await api.get('/api/exports');
      return res.data;
    },
    staleTime: 30 * 1000,
    refetchInterval: (query) => {
      const data = query?.state?.data || query; // fallback for different react-query v5/v4 signatures
      const exportsList = data?.exports || [];
      return exportsList.some(e => e.status === 'pending' || e.status === 'PENDING') ? 5000 : false;
    },
    retry: 0,
  });

  const safeData = isError ? MOCK_EXPORTS_DATA : data;

  return {
    data: safeData,
    isLoading: isLoading && !isError,
    isError,
    error,
    refetch
  };
};

export const useRequestExport = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (filters) => {
      const res = await api.post('/api/exports', filters);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['exports'] });
    },
  });
};

export const useDownloadExport = () => {
  return useMutation({
    mutationFn: async (jobId) => {
      const res = await api.get(`/api/exports/${jobId}/download`, {
        responseType: 'blob',
      });
      // Trigger browser download
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `export-${jobId}.csv`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    },
  });
};
