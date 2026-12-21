import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import WebsiteAuditPanel from './WebsiteAuditPanel';

const startAudit = vi.fn();

vi.mock('../hooks/useWebsiteAudits', () => ({
  useWebsiteAudits: () => ({ data: [] }),
  useWebsiteAuditDetail: () => ({ data: undefined }),
  useAssociateWebsite: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useStartWebsiteAudit: () => ({ mutateAsync: startAudit, isPending: false }),
  useCancelWebsiteAudit: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useAssessRecommendation: () => ({ mutateAsync: vi.fn(), isPending: false }),
}));

describe('WebsiteAuditPanel provider candidates', () => {
  beforeEach(() => startAudit.mockClear());

  it('stages an unverified provider URL without starting an audit', () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <WebsiteAuditPanel lead={{
          id: 'synthetic-lead',
          website: null,
          website_status: 'unknown',
          website_association_status: 'unavailable',
          provider_website_candidates: ['https://candidate.example.test/'],
        }} />
      </QueryClientProvider>,
    );

    expect(screen.getByRole('group', { name: 'Provider website candidates' })).toBeTruthy();
    expect(screen.getByText('Provider-supplied website candidates · unverified')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'USE AS CANDIDATE' }));

    expect(screen.getByLabelText('Website URL').value).toBe('https://candidate.example.test/');
    expect(startAudit).not.toHaveBeenCalled();
  });
});
