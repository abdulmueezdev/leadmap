import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';
import { supabase } from '../lib/supabase';

export const useSettings = () => {
  return useQuery({
    queryKey: ['settings'],
    queryFn: async () => {
      const [response, authResponse] = await Promise.all([
        api.get('/v1/settings'),
        supabase ? supabase.auth.getUser() : Promise.resolve({ data: { user: null } }),
      ]);
      const value = response.data.data;
      return {
        account: { displayName: value.user_first_name || '', email: authResponse.data.user?.email || '' },
        scanDefaults: {
          targetNiche: value.niche || '',
          targetCity: value.target_city || '',
          mockDataMode: Boolean(value.mock_data_mode),
          defaultLimit: value.default_max_results || 20,
        },
        outreach: {
          tone: ({ friendly_professional: 'Professional', friendly: 'Friendly', direct: 'Direct', consultative: 'Consultative' })[value.outreach_tone] || value.outreach_tone || 'Professional',
          senderName: value.user_first_name || '',
          signature: value.outreach_signature || '',
        },
      };
    },
    staleTime: 5 * 60 * 1000,
    retry: 0,
  });
};

export const useUpdateSettings = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (sectionData) => {
      let payload = {};
      if (sectionData.section === 'account') {
        payload.user_first_name = sectionData.displayName;
      } else if (sectionData.section === 'scanDefaults') {
        payload.niche = sectionData.targetNiche;
        payload.target_city = sectionData.targetCity;
        payload.default_max_results = sectionData.defaultLimit;
      } else if (sectionData.section === 'outreach') {
        payload.outreach_tone = sectionData.tone;
        payload.user_first_name = sectionData.senderName;
        payload.outreach_signature = sectionData.signature;
      }
      const response = await api.patch('/v1/settings', payload);
      return response.data.data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['settings'] }),
  });
};
