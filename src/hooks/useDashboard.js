import { useState, useEffect } from 'react';

// TODO: Replace with API call
const mockKpis = {
  emailsGenerated: 84,
  emailsCopied: 61,
  leadsSuppressed: 38,
  exportsCreated: 7,
};

// TODO: Replace with API call
const mockEmailVelocity = [
  { name: 'Mon', velocity: 12 },
  { name: 'Tue', velocity: 19 },
  { name: 'Wed', velocity: 15 },
  { name: 'Thu', velocity: 28 },
  { name: 'Fri', velocity: 22 },
  { name: 'Sat', velocity: 34 },
  { name: 'Sun', velocity: 45 },
];

// TODO: Replace with API call
const mockConversionMass = [
  { name: 'Restaurants', mass: 45 },
  { name: 'Roofing', mass: 84 },
  { name: 'Plumbers', mass: 62 },
  { name: 'Lawyers', mass: 28 },
];

// TODO: Replace with API call
const mockRecentLeads = [
  { id: 1, name: 'Acme Roofing Co.', score: 88, status: 'High Intent' },
  { id: 2, name: 'Texas Plumbing Pros', score: 72, status: 'Medium Intent' },
  { id: 3, name: 'Austin Legal Group', score: 45, status: 'Low Intent' },
];

export const useDashboard = () => {
  const [data, setData] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    // Simulate network delay
    const timer = setTimeout(() => {
      setData({
        kpis: mockKpis,
        emailVelocity: mockEmailVelocity,
        conversionMass: mockConversionMass,
        recentLeads: mockRecentLeads,
      });
      setIsLoading(false);
    }, 1500);

    return () => clearTimeout(timer);
  }, []);

  return { data, isLoading };
};
