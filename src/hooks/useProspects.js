import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';

const invalidateProspects = (client) => Promise.all([
  client.invalidateQueries({ queryKey: ['prospects'] }),
  client.invalidateQueries({ queryKey: ['prospect-dashboard'] }),
  client.invalidateQueries({ queryKey: ['prospect'] }),
  client.invalidateQueries({ queryKey: ['prospect-by-place'] }),
]);

export const useProspects = (filters = {}) => useQuery({
  queryKey: ['prospects', filters],
  queryFn: async () => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '' && value !== false) params.set(key, String(value));
    });
    const response = await api.get(`/v1/prospects?${params.toString()}`);
    return { items: response.data.data || [], total: response.data.meta?.total || 0 };
  },
  retry: 0,
});

export const useProspectByPlace = (placeId) => useQuery({
  queryKey: ['prospect-by-place', placeId],
  queryFn: async () => (await api.get(`/v1/prospects/by-place/${placeId}`)).data.data,
  enabled: Boolean(placeId),
  retry: 0,
});

export const useProspect = (prospectId) => useQuery({
  queryKey: ['prospect', prospectId],
  queryFn: async () => (await api.get(`/v1/prospects/${prospectId}`)).data.data,
  enabled: Boolean(prospectId),
  retry: 0,
});

export const useProspectDashboard = () => useQuery({
  queryKey: ['prospect-dashboard'],
  queryFn: async () => (await api.get('/v1/prospects/dashboard')).data.data,
  staleTime: 30_000,
  retry: 0,
});

export const useSaveProspect = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (placeId) => (await api.post(`/v1/prospects/from-place/${placeId}`)).data.data,
    onSuccess: invalidateProspects.bind(null, client),
  });
};

export const useUpdateProspect = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, patch }) => (await api.patch(`/v1/prospects/${id}`, patch)).data.data,
    onMutate: async ({ id, patch }) => {
      await client.cancelQueries({ queryKey: ['prospect', id] });
      const previous = client.getQueryData(['prospect', id]);
      if (previous) client.setQueryData(['prospect', id], { ...previous, ...patch });
      return { previous, id };
    },
    onError: (_error, _variables, context) => {
      if (context?.previous) client.setQueryData(['prospect', context.id], context.previous);
    },
    onSettled: () => invalidateProspects(client),
  });
};

export const useChangeProspectStage = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, stage, version }) => (await api.post(`/v1/prospects/${id}/stage`, { stage, version })).data.data,
    onMutate: async ({ id, stage }) => {
      const lists = client.getQueriesData({ queryKey: ['prospects'] });
      await client.cancelQueries({ queryKey: ['prospects'] });
      for (const [key, data] of lists) {
        if (data?.items) client.setQueryData(key, { ...data, items: data.items.map((item) => item.id === id ? { ...item, stage } : item) });
      }
      return { lists };
    },
    onError: (_error, _variables, context) => {
      context?.lists?.forEach(([key, data]) => client.setQueryData(key, data));
    },
    onSettled: () => invalidateProspects(client),
  });
};

export const useAddProspectNote = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, note }) => (await api.post(`/v1/prospects/${id}/notes`, { note })).data.data,
    onSuccess: invalidateProspects.bind(null, client),
  });
};

const useProspectAction = (path) => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (id) => (await api.post(`/v1/prospects/${id}/${path}`)).data.data,
    onSuccess: invalidateProspects.bind(null, client),
  });
};

export const useArchiveProspect = () => useProspectAction('archive');
export const useRestoreProspect = () => useProspectAction('restore');

export const useDeleteProspect = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (id) => (await api.delete(`/v1/prospects/${id}`)).data.data,
    onSuccess: invalidateProspects.bind(null, client),
  });
};
