import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import DiscoverPage from './DiscoverPage';

const fixtures = vi.hoisted(() => ({ candidates: [] }));

vi.mock('../hooks/useScan', () => ({
  useDiscoveryOptions: () => ({ data: { providers: [], categories: [], locations: [], services: [] } }),
  useStartScan: () => ({ isPending: false, isError: false, mutateAsync: vi.fn(), reset: vi.fn() }),
  useScanProgress: () => ({ data: {
    id: 'private-scan-id', status: 'completed', max_results: 20, total_places: 2,
    opportunity_intent: { service: 'technical_seo' }, provider_metadata: { discovery_source: 'local_regional_index' },
  } }),
  useCancelScan: () => ({ isPending: false, mutate: vi.fn() }),
  useScanHistory: () => ({ data: [] }),
  useOpportunityResults: () => ({ data: {
    profile_id: 'private-profile-id',
    summary: { discovered_records: fixtures.candidates.length, research_needed: fixtures.candidates.length },
    candidates: fixtures.candidates,
  }, isLoading: false, isError: false }),
}));

function candidate({ id, name, label, status, websiteStatus, url, category = 'restaurant' }) {
  return {
    place_id: id,
    name,
    city: 'Lahore',
    category,
    service: 'technical_seo',
    status,
    selected_why: 'Research candidate summary.',
    evidence_reason: 'Qualification evidence is not sufficient.',
    next_research_action: 'Review the verified official website using the existing workflow.',
    research_priority: {
      label,
      reason: 'This record supports further research only.',
      evidence_quality: 'provider record only',
      evidence_freshness: 'unavailable',
      available_evidence: ['The business matched the selected provider category filter.'],
      missing_information: ['Verify current operating status through permitted evidence.'],
      contradictions: [],
      next_action: 'Review the existing local evidence.',
      qualification_note: 'Existing qualification rules still apply.',
      audit_failure_explanation: null,
    },
    website: { status: websiteStatus, candidate_url: url, association_status: 'candidate_uncertain' },
    audit: { status: 'not_audited' },
    provenance: { provider: 'overture_places', release: '2026-11-18.0', attribution: '© Overture Maps Foundation' },
  };
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const rendered = render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/discover?scan_id=private-scan-id']}>
        <DiscoverPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { ...rendered, client };
}

describe('Discover opportunity research results', () => {
  beforeEach(() => {
    fixtures.candidates = [
      candidate({ id: 'private-place-1', name: 'Alpha Cafe', label: 'Additional evidence needed', status: 'research_needed', websiteStatus: 'unverified_candidate', url: 'https://synthetic.example.test' }),
      candidate({ id: 'private-place-2', name: 'Beta Restaurant', label: 'Limited research information', status: 'research_needed', websiteStatus: 'unknown', url: null }),
    ];
  });

  it('shows research priority and qualification separately with readable evidence', () => {
    const { client } = renderPage();
    expect(screen.getByText(/Research priority: Additional evidence needed/)).toBeInTheDocument();
    expect(screen.getAllByText(/Qualification: Research needed/)).toHaveLength(2);
    expect(screen.getAllByText('The business matched the selected provider category filter.')).toHaveLength(2);
    expect(screen.getAllByText(/Source: Overture Places · release 2026-11-18.0/)).toHaveLength(2);
    expect(screen.queryByText(/private-(scan|profile|place)-/)).not.toBeInTheDocument();
    client.clear();
  });

  it('filters by research priority and known website evidence', () => {
    const { client } = renderPage();
    fireEvent.change(screen.getByLabelText('Filter by research priority'), { target: { value: 'Limited research information' } });
    expect(screen.getByText('Beta Restaurant')).toBeInTheDocument();
    expect(screen.queryByText('Alpha Cafe')).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Filter by website evidence'), { target: { value: 'candidate' } });
    expect(screen.getByText('No candidates match these filters. Change one or more filters to view the available results.')).toBeInTheDocument();
    expect(screen.getByText(/Showing 0–0 of 0 matching research candidates/)).toBeInTheDocument();
    client.clear();
  });

  it('filters qualification separately and sorts by the selected evidence fields', () => {
    fixtures.candidates[1].status = 'qualified';
    const { client } = renderPage();
    fireEvent.change(screen.getByLabelText('Filter by qualification'), { target: { value: 'qualified' } });
    expect(screen.getByText('Beta Restaurant')).toBeInTheDocument();
    expect(screen.queryByText('Alpha Cafe')).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Sort research results'), { target: { value: 'name' } });
    client.clear();
  });

  it('paginates larger result sets without changing the service result cap', () => {
    fixtures.candidates = Array.from({ length: 12 }, (_, index) => candidate({
      id: `private-place-${index + 1}`,
      name: `Business ${String(index + 1).padStart(2, '0')}`,
      label: 'Additional evidence needed',
      status: 'research_needed',
      websiteStatus: 'unverified_candidate',
      url: 'https://synthetic.example.test',
    }));
    const { client } = renderPage();
    expect(screen.getByText(/Showing 1–10 of 12 matching research candidates/)).toBeInTheDocument();
    expect(screen.getByText('Business 10')).toBeInTheDocument();
    expect(screen.queryByText('Business 11')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Next results' }));
    expect(screen.getByText('Page 2 of 2')).toBeInTheDocument();
    expect(screen.getByText('Business 11')).toBeInTheDocument();
    expect(screen.queryByText('Business 10')).not.toBeInTheDocument();
    client.clear();
  });
});
