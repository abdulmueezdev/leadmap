import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';

export const useWebsiteAudits = (placeId) => useQuery({
  queryKey: ['websiteAudits', placeId],
  queryFn: async () => (await api.get(`/v1/leads/${placeId}/website-audits?limit=20`)).data.data || [],
  enabled: Boolean(placeId),
  refetchInterval: (query) => (query.state.data || []).some((audit) => ['pending', 'running'].includes(audit.status)) ? 1200 : false,
  retry: 0,
});

export const useWebsiteAuditDetail = (auditId) => useQuery({
  queryKey: ['websiteAudit', auditId],
  queryFn: async () => (await api.get(`/v1/website-audits/${auditId}`)).data.data,
  enabled: Boolean(auditId),
  refetchInterval: (query) => ['pending', 'running'].includes(query.state.data?.status) ? 1000 : false,
  retry: 0,
});

export const useAssociateWebsite = (placeId) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (websiteUrl) => (await api.patch(`/v1/leads/${placeId}/website`, { website_url: websiteUrl || null })).data.data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['lead', placeId] });
      queryClient.invalidateQueries({ queryKey: ['leads'] });
    },
  });
};

export const useStartWebsiteAudit = (placeId) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => (await api.post(`/v1/leads/${placeId}/website-audits`)).data.data,
    onSuccess: (audit) => {
      queryClient.setQueryData(['websiteAudit', audit.id], { ...audit, pages: [], findings: [], contacts: [], recommendations: [] });
      queryClient.invalidateQueries({ queryKey: ['websiteAudits', placeId] });
      queryClient.invalidateQueries({ queryKey: ['leads'] });
    },
  });
};

export const useCancelWebsiteAudit = (placeId) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (auditId) => (await api.post(`/v1/website-audits/${auditId}/cancel`)).data.data,
    onSuccess: (audit) => {
      queryClient.setQueryData(['websiteAudit', audit.id], audit);
      queryClient.invalidateQueries({ queryKey: ['websiteAudits', placeId] });
    },
  });
};
