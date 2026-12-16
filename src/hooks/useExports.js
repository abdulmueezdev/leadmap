import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';

export const useExports = () => {
  return useQuery({
    queryKey: ['exports'],
    queryFn: async () => (await api.get('/v1/exports')).data.data || [],
    staleTime: 30 * 1000,
    refetchInterval: (query) => query.state.data?.some((item) => item.status === 'pending' || item.status === 'running') ? 5000 : false,
    retry: 0,
  });
};

export const useRequestExport = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (filters) => (await api.post('/v1/exports', filters)).data.data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['exports'] }),
  });
};

export const useDownloadExport = () => useMutation({
  mutationFn: async (exportId) => {
    const response = await api.get(`/v1/exports/${exportId}/download`, { responseType: 'blob' });
    const url = window.URL.createObjectURL(response.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = `leadmap-export-${exportId}.zip`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
});
