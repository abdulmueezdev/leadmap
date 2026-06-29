import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';

export const useSettings = () => {
  return useQuery({
    queryKey: ['settings'],
    queryFn: async () => {
      const res = await api.get('/api/settings');
      // map backend snake_case to camelCase
      return {
        account: {
          displayName: res.data.account.display_name,
          email: res.data.account.email,
        },
        scanDefaults: {
          defaultLimit: res.data.scan_defaults.default_limit,
          autoEnrich: res.data.scan_defaults.auto_enrich,
        },
        outreach: {
          senderName: res.data.outreach.sender_name,
          signature: res.data.outreach.signature,
        }
      };
    },
    staleTime: 5 * 60 * 1000,
  });
};

export const useUpdateSettings = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (sectionData) => {
      // transform frontend camelCase back to snake_case for the API
      let payload = { section: sectionData.section };
      if (sectionData.section === 'account') {
        payload.data = { display_name: sectionData.displayName };
      } else if (sectionData.section === 'scanDefaults') {
        payload.data = { default_limit: sectionData.defaultLimit, auto_enrich: sectionData.autoEnrich };
      } else if (sectionData.section === 'outreach') {
        payload.data = { sender_name: sectionData.senderName, signature: sectionData.signature };
      }
      const res = await api.patch('/api/settings', payload);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['settings'] });
    },
  });
};
