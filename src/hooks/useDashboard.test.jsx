import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../lib/api';
import { useDashboardStats } from './useDashboard';

vi.mock('../lib/api', () => ({ api: { get: vi.fn() } }));

const wrapperFor = (client) => ({ children }) => (
  <QueryClientProvider client={client}>{children}</QueryClientProvider>
);

describe('useDashboardStats', () => {
  beforeEach(() => vi.clearAllMocks());

  it('settles the dashboard query from the API data envelope', async () => {
    const stats = {
      totalLeadsDiscovered: 0,
      averageLeadScore: 0,
      highPriorityLeads: 0,
      emailsGenerated: 0,
    };
    api.get.mockResolvedValue({ data: { data: stats } });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { result } = renderHook(() => useDashboardStats(), { wrapper: wrapperFor(client) });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(stats);
    client.clear();
  });
});
