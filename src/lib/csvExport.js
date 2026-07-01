/**
 * Generate CSV from leads array
 * @param {Array} leads 
 * @param {boolean} includeDrafts 
 * @returns {string} CSV content
 */
export function generateCSV(leads, includeDrafts = false) {
  const headers = [
    'Business Name', 'City', 'Rating', 'Reviews', 'Lead Score',
    'Signals', 'Phone', 'Email', 'Website', 'Address',
    'Has Website', 'Has Contact Form'
  ];
  
  if (includeDrafts) headers.push('AI Email Draft');

  const escapeField = (field) => {
    const str = String(field ?? '');
    if (str.includes(',') || str.includes('"') || str.includes('\n')) {
      return `"${str.replace(/"/g, '""')}"`;
    }
    return str;
  };

  const rows = leads.map(lead => {
    const row = [
      lead.name,
      lead.city,
      lead.rating ?? '',
      lead.reviewCount ?? '',
      lead.score ?? '',
      (lead.signals || []).join('; '),
      lead.phone ?? '',
      lead.email ?? '',
      lead.website ?? '',
      lead.address ?? '',
      lead.hasWebsite ? 'Yes' : 'No',
      lead.hasContactForm ? 'Yes' : 'No'
    ];
    
    if (includeDrafts) row.push(lead.aiDraft ?? '');
    return row.map(escapeField).join(',');
  });

  return [headers.join(','), ...rows].join('\n');
}

/**
 * Trigger browser download of CSV
 * @param {string} csvContent 
 * @param {string} filename 
 */
export function downloadCSV(csvContent, filename = 'leadmap-export.csv') {
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.style.visibility = 'hidden';
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  
  URL.revokeObjectURL(url);
}
