import { describe, expect, it } from 'vitest';
import {
  humanizeIdentifier,
  opportunityMetricLabel,
  qualificationStatusLabel,
  providerLabel,
  regionalIndexStatusLabel,
  scanStatusLabel,
} from './presentation';

describe('human-readable product labels', () => {
  it('keeps qualification outcomes clear without claiming buying intent', () => {
    expect(qualificationStatusLabel('research_needed')).toBe('Research needed');
    expect(qualificationStatusLabel('qualified')).toBe('Qualified by available evidence');
  });

  it('renders discovery metrics as plain language', () => {
    expect(opportunityMetricLabel('failed_or_restricted_audits')).toBe('Website checks incomplete or restricted');
  });

  it('renders scan and pilot states without internal separators', () => {
    expect(scanStatusLabel('gathering')).toBe('Finding businesses');
    expect(regionalIndexStatusLabel('authorization_blocked')).toBe('Owner authorization required');
    expect(humanizeIdentifier('candidate_uncertain')).toBe('Candidate uncertain');
    expect(providerLabel('overture_places')).toBe('Overture Places');
    expect(humanizeIdentifier(null)).toBe('Unknown');
  });
});
