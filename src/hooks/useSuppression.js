import { useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';

export const useSuppressLead = () => {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: async ({ leadId, businessName }) => {
      const res = await api.post('/api/suppression', { lead_id: leadId, business_name: businessName });
      return res.data;
    },
    onSuccess: () => {
      // Invalidate leads cache so suppressed lead disappears
      queryClient.invalidateQueries({ queryKey: ['leads'] });
    },
  });
};

import { useState } from 'react';

// Mock hook restored for SuppressionPage.jsx since backend GET for suppressions isn't wired yet
export const useSuppression = () => {
  const [data, setData] = useState([
    { id: '1', businessName: 'MOCK SUPPRESSED LEAD 1', city: 'Austin, TX', dateSuppressed: new Date().toISOString(), reason: 'User suppressed' }
  ]);
  const isLoading = false;
  
  const unsuppress = (id) => setData(prev => prev.filter(x => x.id !== id));
  const clearAll = () => setData([]);
  
  return { data, isLoading, unsuppress, clearAll };
};
