import { useState, useEffect } from 'react';

// TODO: Replace with API call
const mockLeads = [
  { id: 'lead-0', name: 'Apex Roofing & Exteriors', city: 'Chicago, IL', score: 85, signals: ['No Website', 'Low Rating', 'Unclaimed'], scan: 'Roofers · Chicago', date: '2025-06-28T10:30:00Z', rating: 3.8, reviews: 14 },
  { id: 'lead-1', name: 'Precision Plumbing Inc.', city: 'Austin, TX', score: 72, signals: ['Low Reviews', 'No Contact Form'], scan: 'Plumbers · Austin', date: '2025-06-27T14:15:00Z', rating: 4.5, reviews: 3 },
  { id: 'lead-2', name: 'Elite Dental Care', city: 'Houston, TX', score: 91, signals: ['No Website', 'Low Rating', 'No Contact Form', 'Unclaimed'], scan: 'Dentists · Houston', date: '2025-06-26T09:45:00Z', rating: 3.2, reviews: 42 },
  { id: 'lead-3', name: 'Sunrise Landscaping', city: 'Phoenix, AZ', score: 45, signals: ['Low Reviews'], scan: 'Landscaping · Phoenix', date: '2025-06-25T11:20:00Z', rating: 4.8, reviews: 2 },
  { id: 'lead-4', name: 'Citywide HVAC Services', city: 'Denver, CO', score: 68, signals: ['Unclaimed', 'Low Rating'], scan: 'HVAC · Denver', date: '2025-06-24T16:00:00Z', rating: 3.9, reviews: 112 },
  { id: 'lead-5', name: 'Pro Cleaners', city: 'Seattle, WA', score: 88, signals: ['No Website', 'No Contact Form', 'Unclaimed'], scan: 'Cleaning · Seattle', date: '2025-06-23T13:10:00Z', rating: 4.1, reviews: 8 },
  { id: 'lead-6', name: 'Lakeside Auto Repair', city: 'Minneapolis, MN', score: 55, signals: ['Low Rating'], scan: 'Auto · Minneapolis', date: '2025-06-22T08:30:00Z', rating: 3.5, reviews: 45 },
  { id: 'lead-7', name: 'Downtown Legal Group', city: 'Chicago, IL', score: 35, signals: [], scan: 'Lawyers · Chicago', date: '2025-06-21T15:45:00Z', rating: 4.9, reviews: 320 },
  { id: 'lead-8', name: 'Bayside Pest Control', city: 'Tampa, FL', score: 77, signals: ['No Website', 'Low Reviews'], scan: 'Pest · Tampa', date: '2025-06-20T10:05:00Z', rating: 4.0, reviews: 5 },
  { id: 'lead-9', name: 'Mountain View Painting', city: 'Salt Lake City, UT', score: 62, signals: ['Unclaimed'], scan: 'Painters · SLC', date: '2025-06-19T14:50:00Z', rating: 4.2, reviews: 19 },
];

export const useLeads = (searchTerm) => {
  const [data, setData] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    setIsLoading(true);
    // Simulate network delay
    const timer = setTimeout(() => {
      let filtered = mockLeads;
      if (searchTerm) {
        const lowerTerm = searchTerm.toLowerCase();
        filtered = mockLeads.filter(
          l => l.name.toLowerCase().includes(lowerTerm) || l.city.toLowerCase().includes(lowerTerm)
        );
      }
      setData(filtered);
      setIsLoading(false);
    }, 400);

    return () => clearTimeout(timer);
  }, [searchTerm]);

  return { data, isLoading };
};

export const useLeadDetail = (id) => {
  const [data, setData] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    setIsLoading(true);
    const timer = setTimeout(() => {
      const baseLead = mockLeads.find(l => l.id === id) || mockLeads[0];
      setData({
        ...baseLead,
        phone: '+1-312-555-0192',
        email: null,
        website: null,
        address: '123 Main St, Chicago, IL 60601',
        socials: { facebook: true, yelp: true, linkedin: false, instagram: false },
        techStack: ['WordPress', 'Google Analytics'],
        scoring: {
          total: baseLead.score,
          breakdown: [
            { id: 1, label: 'NO WEBSITE', points: 30 },
            { id: 2, label: 'LOW RATING (<4.0)', points: 25 },
            { id: 3, label: 'UNCLAIMED LISTING', points: 20 },
            { id: 4, label: 'NO CONTACT FORM', points: 10 }
          ].slice(0, baseLead.signals.length || 2)
        },
        drafts: [
          {
            id: 'draft-1',
            type: 'Cold Outbound',
            subject: `Question about ${baseLead.name}'s website`,
            body: `Hi team,\n\nI noticed ${baseLead.name} doesn't have a website listed on your Google profile. Are you currently taking new customers in ${baseLead.city}?\n\nBest,\nAbdulmueez`
          }
        ]
      });
      setIsLoading(false);
    }, 600);

    return () => clearTimeout(timer);
  }, [id]);

  return { data, isLoading };
};
