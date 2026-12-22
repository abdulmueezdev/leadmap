import React from 'react';
import { QueryClient, QueryClientProvider, useQueryClient } from '@tanstack/react-query';
import { fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ProspectsPage from './ProspectsPage';

const mocks = vi.hoisted(() => ({
  useProspects: vi.fn(), useProspectDashboard: vi.fn(), useChangeProspectStage: vi.fn(),
  useArchiveProspect: vi.fn(), useRestoreProspect: vi.fn(), useDeleteProspect: vi.fn(),
  post: vi.fn(),
}));

vi.mock('../hooks/useProspects', async () => {
  const actual = await vi.importActual('../hooks/useProspects');
  return {
    ...actual,
    useProspects: mocks.useProspects,
    useProspectDashboard: mocks.useProspectDashboard,
    useChangeProspectStage: mocks.useChangeProspectStage,
    useArchiveProspect: mocks.useArchiveProspect,
    useRestoreProspect: mocks.useRestoreProspect,
    useDeleteProspect: mocks.useDeleteProspect,
  };
});

vi.mock('../lib/api', () => ({ api: { post: mocks.post } }));

const fixture = {
  id: 'prospect-one', place_id: 'place-one', name: 'Synthetic Restaurant', city: 'Lahore', category: 'restaurant',
  priority: 'normal', stage: 'saved_for_research', version: 1, service_interests: [],
  next_action: null, follow_up_at: null,
};

function renderPage() {
  return render(<MemoryRouter initialEntries={['/prospects']}>
    <Routes><Route path="/prospects" element={<ProspectsPage />} /></Routes>
  </MemoryRouter>);
}

describe('Prospect pipeline controls', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.useProspects.mockReturnValue({ data: { items: [fixture], total: 1 }, isLoading: false, isError: false, refetch: vi.fn() });
    mocks.useProspectDashboard.mockReturnValue({ data: { stage_counts: { saved_for_research: 1 }, due_follow_ups: 0, overdue_follow_ups: 0 }, isLoading: false, isError: false });
    mocks.useChangeProspectStage.mockReturnValue({ mutate: vi.fn(), isPending: false, isError: false });
    mocks.useArchiveProspect.mockReturnValue({ mutate: vi.fn(), isError: false });
    mocks.useRestoreProspect.mockReturnValue({ mutate: vi.fn(), isError: false });
    mocks.useDeleteProspect.mockReturnValue({ mutate: vi.fn(), isError: false });
  });

  it('shows a useful empty state and a discover route for an empty account', () => {
    mocks.useProspects.mockReturnValue({ data: { items: [], total: 0 }, isLoading: false, isError: false, refetch: vi.fn() });
    renderPage();
    expect(screen.getByRole('heading', { name: 'Your prospect pipeline is empty' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Go to Discover' })).toHaveAttribute('href', '/discover');
  });

  it('offers only the next valid manual stage and opens an accessible pipeline view', () => {
    const change = { mutate: vi.fn(), isPending: false, isError: false };
    mocks.useChangeProspectStage.mockReturnValue(change);
    renderPage();
    const stage = screen.getByRole('combobox', { name: 'Pipeline stage for Synthetic Restaurant' });
    expect([...stage.options].map((option) => option.value)).toEqual(['saved_for_research', 'research_in_progress']);
    fireEvent.change(stage, { target: { value: 'research_in_progress' } });
    expect(change.mutate).toHaveBeenCalledWith({ id: 'prospect-one', stage: 'research_in_progress', version: 1 });
    fireEvent.click(screen.getByRole('button', { name: 'PIPELINE' }));
    expect(screen.getByRole('region', { name: 'Pipeline columns' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Saved for research, 1 prospects' })).toBeInTheDocument();
  });

  it('explains read errors without showing a misleading empty state', () => {
    mocks.useProspects.mockReturnValue({ data: undefined, isLoading: false, isError: true, refetch: vi.fn() });
    renderPage();
    expect(screen.getByRole('alert')).toHaveTextContent('Prospects are temporarily unavailable');
    expect(screen.queryByRole('heading', { name: 'Your prospect pipeline is empty' })).not.toBeInTheDocument();
  });
});

describe('Failed prospect stage mutation recovery', () => {
  it('restores the last confirmed stage after an API rejection', async () => {
    const { useChangeProspectStage: useRealChangeProspectStage } = await vi.importActual('../hooks/useProspects');
    mocks.post.mockRejectedValue(new Error('conflict'));
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(['prospects', {}], { items: [fixture], total: 1 });
    const wrapper = ({ children }) => <QueryClientProvider client={client}>{children}</QueryClientProvider>;
    const { result } = renderHook(() => ({ mutation: useRealChangeProspectStage(), client: useQueryClient() }), { wrapper });
    await expect(result.current.mutation.mutateAsync({ id: 'prospect-one', stage: 'research_in_progress', version: 1 }))
      .rejects.toThrow();
    await waitFor(() => expect(result.current.client.getQueryData(['prospects', {}]).items[0].stage)
      .toBe('saved_for_research'));
    client.clear();
  });
});
