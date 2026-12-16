import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderHook, waitFor } from '@testing-library/react';
import { api } from '../lib/api';
import { useLeadDetail, useLeads } from './useLeads';

vi.mock('../lib/api', () => ({ api: { get: vi.fn(), post: vi.fn() } }));

const createWrapper = () => {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return ({ children }) => <QueryClientProvider client={client}>{children}</QueryClientProvider>;
};

describe('lead API error handling', () => {
  beforeEach(() => vi.clearAllMocks());

  it('returns an error and no lead rows when the list API fails', async () => {
    api.get.mockRejectedValue(new Error('offline'));
    const { result } = renderHook(() => useLeads(), { wrapper: createWrapper() });

    await waitFor(() => expect(result.current.isError).toBe(true));

    expect(result.current.data).toBeUndefined();
  });

  it('returns an error and no unrelated detail when a lead request fails', async () => {
    api.get.mockRejectedValue(new Error('not found'));
    const { result } = renderHook(() => useLeadDetail('lead-a'), { wrapper: createWrapper() });

    await waitFor(() => expect(result.current.isError).toBe(true));

    expect(result.current.data).toBeUndefined();
  });
});
