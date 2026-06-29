import { useState, useEffect } from 'react';

const MOCK_LEADS = Array.from({ length: 15 }).map((_, i) => ({
  id: `lead-${i}`,
  name: i % 3 === 0 ? `Acme Roofing ${i}` : (i % 2 === 0 ? `Texas Plumbing ${i}` : `Austin Legal ${i}`),
  city: 'Austin, TX',
  score: Math.floor(Math.random() * 60) + 40, // 40-99
  signals: i % 2 === 0 ? ['New Location', 'Low Reviews'] : ['Missing Website', 'No Google Ads', 'Unclaimed Profile', 'Bad SEO'],
  scan: `Scan-${Math.floor(i/5) + 1}`,
  date: new Date(Date.now() - i * 86400000).toISOString().split('T')[0],
}));

export const useLeads = (searchQuery) => {
  const [data, setData] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    setIsLoading(true);
    const timer = setTimeout(() => {
      if (!searchQuery) {
        setData(MOCK_LEADS);
      } else {
        const lowerQ = searchQuery.toLowerCase();
        setData(MOCK_LEADS.filter(l => 
          l.name.toLowerCase().includes(lowerQ) || 
          l.city.toLowerCase().includes(lowerQ)
        ));
      }
      setIsLoading(false);
    }, 500); // Network mock delay

    return () => clearTimeout(timer);
  }, [searchQuery]);

  return { data, isLoading };
};
