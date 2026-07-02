import { MOCK_LEADS_DATA as initialLeads } from '../hooks/useLeads';
import { MOCK_SUPPRESSION_DATA as initialSuppressionsObj } from './mockData';

export let activeLeads = [...initialLeads];
export let activeSuppressions = [...initialSuppressionsObj.suppressions];

export function suppressLead(leadId, reason = 'Manually suppressed') {
  const leadIndex = activeLeads.findIndex(l => l.id === leadId);
  if (leadIndex === -1) return null;
  
  const lead = activeLeads[leadIndex];
  
  // Remove from active leads
  activeLeads.splice(leadIndex, 1);
  
  // Add to suppressions
  const suppressionEntry = {
    id: `supp-${Date.now()}`,
    leadId: lead.id,
    business_name: lead.name,
    city: lead.city,
    date_suppressed: new Date().toISOString(),
    reason,
  };
  
  activeSuppressions.unshift(suppressionEntry);
  
  return suppressionEntry;
}

export function unSuppressLead(suppressionId) {
  const suppIndex = activeSuppressions.findIndex(s => s.id === suppressionId);
  if (suppIndex === -1) return null;
  
  const suppression = activeSuppressions[suppIndex];
  
  // Find original lead data
  const originalLead = initialLeads.find(l => l.id === suppression.leadId);
  
  if (originalLead) {
    activeLeads.push(originalLead);
    // Sort by original order
    activeLeads.sort((a, b) => {
      const idxA = initialLeads.findIndex(l => l.id === a.id);
      const idxB = initialLeads.findIndex(l => l.id === b.id);
      return idxA - idxB;
    });
  }
  
  activeSuppressions.splice(suppIndex, 1);
  return suppression;
}

export function clearAllSuppressions() {
  activeLeads.splice(0, activeLeads.length, ...initialLeads);
  activeSuppressions.splice(0, activeSuppressions.length);
}
