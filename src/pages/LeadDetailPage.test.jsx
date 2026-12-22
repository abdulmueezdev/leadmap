import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import LeadDetailPage from './LeadDetailPage';

const mocks = vi.hoisted(() => ({
  lead: {
    id: 'synthetic-lead-id', name: 'Synthetic Fixture Business', city: 'Lahore',
    rating: null, reviewCount: null, phone: null, email: null, score: null,
    suppressed: false, website: null, website_status: 'unknown',
    website_association_status: 'unavailable', address: null,
    source_provider: 'overture_places', primary_category: 'restaurant',
    operating_status: 'unknown', source_data_version: '2026-11-18.0',
    collected_at: null, attribution: null, license_id: null, social: {},
    enrichment: null, techStack: [], scoreBreakdown: [], signals: {},
  },
  useScanProgress: vi.fn(),
  useOpportunityResults: vi.fn(),
}));

vi.mock('../hooks/useLeads', () => ({
  useLeadDetail: () => ({ data: mocks.lead, isLoading: false, isError: false }),
}));
vi.mock('../hooks/useSuppression', () => ({
  useSuppressLead: () => ({ mutateAsync: vi.fn(), isPending: false, isError: false }),
}));
vi.mock('../hooks/useScan', () => ({
  useScanProgress: mocks.useScanProgress,
  useOpportunityResults: mocks.useOpportunityResults,
}));
vi.mock('../components/ui/ScoreBadge', () => ({ default: () => <span>Legacy score</span> }));
vi.mock('../components/ui/SignalChip', () => ({ default: () => null }));
vi.mock('../components/WebsiteAuditPanel', () => ({ default: () => <div>Website audit workflow</div> }));
vi.mock('../components/QualificationPanel', () => ({ LeadQualification: () => <section aria-label="Lead qualification" /> }));
vi.mock('../components/WebsiteInvestigationPanel', () => ({ default: () => <div>Website evidence history workflow</div> }));

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const rendered = render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/leads/synthetic-lead-id?scan_id=synthetic-scan-id']}>
        <Routes><Route path="/leads/:id" element={<LeadDetailPage />} /></Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { ...rendered, client };
}

describe('Lead detail service research summary', () => {
  beforeEach(() => vi.clearAllMocks());

  it('does not request opportunity results for an ordinary scan', () => {
    mocks.useScanProgress.mockReturnValue({ data: { status: 'completed', opportunity_intent: null } });
    mocks.useOpportunityResults.mockReturnValue({ data: null, isLoading: false, isError: false });
    const { client } = renderPage();
    expect(mocks.useOpportunityResults).toHaveBeenCalledWith('synthetic-scan-id', false);
    expect(screen.queryByRole('heading', { name: 'Research summary' })).not.toBeInTheDocument();
    client.clear();
  });

  it('shows service research separately from qualification for an opportunity scan', () => {
    mocks.useScanProgress.mockReturnValue({ data: {
      status: 'completed', opportunity_intent: { service: 'technical_seo' },
    } });
    mocks.useOpportunityResults.mockReturnValue({ data: {
      candidates: [{
        place_id: 'synthetic-lead-id', service: 'technical_seo', status: 'research_needed',
        next_research_action: 'Review the current official website using the existing workflow.',
        research_priority: {
          label: 'Additional evidence needed',
          reason: 'The website association is not verified.',
          qualification_note: 'Existing qualification rules still apply.',
          available_evidence: ['A provider website candidate is recorded.'],
          missing_information: ['Verify the official website association.'],
          contradictions: [], audit_failure_explanation: null,
        },
      }],
    }, isLoading: false, isError: false });
    const { client } = renderPage();
    expect(mocks.useOpportunityResults).toHaveBeenCalledWith('synthetic-scan-id', true);
    expect(screen.getByText((_, node) => node?.tagName === 'P' && node.textContent.includes('Research priority: Additional evidence needed'))).toBeInTheDocument();
    expect(screen.getByText((_, node) => node?.tagName === 'P' && node.textContent.includes('Qualification: Research needed'))).toBeInTheDocument();
    expect(screen.getByText('Verify the official website association.')).toBeInTheDocument();
    client.clear();
  });
});
