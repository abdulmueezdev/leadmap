import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import WebsiteAuditPanel from './WebsiteAuditPanel';

const mocks = vi.hoisted(() => ({
  startAudit: vi.fn(),
  associateWebsite: vi.fn(),
  associationPending: false,
}));

vi.mock('../hooks/useWebsiteAudits', () => ({
  useWebsiteAudits: () => ({ data: [] }),
  useWebsiteAuditDetail: () => ({ data: undefined }),
  useAssociateWebsite: () => ({ mutateAsync: mocks.associateWebsite, isPending: mocks.associationPending }),
  useStartWebsiteAudit: () => ({ mutateAsync: mocks.startAudit, isPending: false }),
  useCancelWebsiteAudit: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useAssessRecommendation: () => ({ mutateAsync: vi.fn(), isPending: false }),
}));

describe('WebsiteAuditPanel provider candidates', () => {
  beforeEach(() => {
    mocks.startAudit.mockClear();
    mocks.associateWebsite.mockClear();
    mocks.associationPending = false;
  });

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
    expect(mocks.startAudit).not.toHaveBeenCalled();
  });

  it('does not audit an edited candidate until it has been saved', () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const lead = {
      id: 'synthetic-lead',
      website: 'https://saved.example.test/',
      website_status: 'present',
      website_association_status: 'user_supplied',
      provider_website_candidates: [],
    };
    const view = (currentLead) => <QueryClientProvider client={client}>
      <WebsiteAuditPanel lead={currentLead} />
    </QueryClientProvider>;
    const { rerender } = render(view(lead));
    const auditButton = screen.getByRole('button', { name: 'START WEBSITE AUDIT' });

    expect(auditButton.disabled).toBe(false);
    fireEvent.change(screen.getByLabelText('Website URL'), {
      target: { value: 'https://new-candidate.example.test/' },
    });
    expect(auditButton.disabled).toBe(true);

    mocks.associationPending = true;
    rerender(view(lead));
    expect(auditButton.disabled).toBe(true);

    mocks.associationPending = false;
    rerender(view({ ...lead, website: 'https://new-candidate.example.test/' }));
    expect(screen.getByLabelText('Website URL').value).toBe('https://new-candidate.example.test/');
    expect(auditButton.disabled).toBe(false);
    fireEvent.click(auditButton);
    expect(mocks.startAudit).toHaveBeenCalledTimes(1);
  });
});
