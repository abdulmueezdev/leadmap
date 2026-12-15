import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';

export const useRules = () => {
  return useQuery({
    queryKey: ['rules'],
    queryFn: async () => {
      const setsResponse = await api.get('/v1/rule-sets');
      const sets = setsResponse.data.data || [];
      const selected = sets.find((item) => item.is_default) || sets[0];
      if (!selected) return [];
      const response = await api.get(`/v1/rule-sets/${selected.id}/rules`);
      return (response.data.data || []).map((rule) => ({
        ...rule,
        enabled: rule.is_enabled,
        points: rule.weight,
        description: `${rule.field} ${rule.operator.replaceAll('_', ' ')}`,
      }));
    },
    staleTime: 5 * 60 * 1000,
    retry: 0,
  });
};

export const useSaveRules = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (rules) => {
      if (!rules.length) return { updated: 0 };
      const ruleSetId = rules[0].rule_set_id;
      const response = await api.patch(`/v1/rule-sets/${ruleSetId}/rules`, {
        rules: rules.map((rule) => ({
          id: rule.id,
          name: rule.name,
          field: rule.field,
          type: rule.type,
          operator: rule.operator,
          value: rule.value,
          weight: rule.weight ?? rule.points ?? 0,
          is_enabled: rule.enabled,
        })),
      });
      return response.data.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['rules'] });
      queryClient.invalidateQueries({ queryKey: ['leads'] });
    },
  });
};
