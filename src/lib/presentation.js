const QUALIFICATION_LABELS = {
  qualified: 'Qualified by available evidence',
  promising: 'Promising candidate',
  research_needed: 'Research needed',
  low_opportunity: 'Low evidence for this service',
  outside_target: 'Outside the selected customer profile',
  excluded: 'Excluded by the customer profile',
};

const OPPORTUNITY_METRIC_LABELS = {
  discovered_records: 'Businesses discovered',
  qualified_prospects: 'Passed qualification checks',
  promising_candidates: 'Promising candidates',
  research_needed: 'Need more research',
  low_opportunity: 'Low evidence for this service',
  failed_or_restricted_audits: 'Website checks incomplete or restricted',
};

const SCAN_STATUS_LABELS = {
  pending: 'Queued',
  gathering: 'Finding businesses',
  enriching: 'Checking website information',
  scoring: 'Reviewing available evidence',
  completed: 'Complete',
  failed: 'Failed',
  cancelled: 'Cancelled',
};

const REGIONAL_INDEX_STATUS_LABELS = {
  ready: 'Ready',
  missing: 'Unavailable',
  expired: 'Expired',
  shutdown: 'Shut down',
  invalid: 'Unavailable after an integrity check',
  unsupported_location: 'Location not supported',
  authorization_blocked: 'Owner authorization required',
  authorization_missing: 'Owner authorization unavailable',
};

const PROVIDER_LABELS = {
  overture_places: 'Overture Places',
  google_places: 'Google Places',
  local_fixture: 'Local test data',
};

export function humanizeIdentifier(value, fallback = 'Unknown') {
  if (typeof value !== 'string' || !value.trim()) return fallback;
  const words = value.trim().replaceAll('_', ' ').replaceAll('-', ' ').replace(/\s+/g, ' ');
  return words[0].toLocaleUpperCase() + words.slice(1);
}

export function qualificationStatusLabel(value) {
  return QUALIFICATION_LABELS[value] || humanizeIdentifier(value);
}

export function opportunityMetricLabel(value) {
  return OPPORTUNITY_METRIC_LABELS[value] || humanizeIdentifier(value);
}

export function scanStatusLabel(value) {
  return SCAN_STATUS_LABELS[value] || humanizeIdentifier(value);
}

export function regionalIndexStatusLabel(value) {
  return REGIONAL_INDEX_STATUS_LABELS[value] || humanizeIdentifier(value);
}

export function providerLabel(value) {
  return PROVIDER_LABELS[value] || humanizeIdentifier(value);
}
