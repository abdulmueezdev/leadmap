import { useState, useEffect } from 'react';

// TODO: Replace with API call
const mockSuppressions = [
  { id: 'sup-1', businessName: 'Acme Roofing Co.', city: 'Chicago, IL', dateSuppressed: '2025-06-28T14:30:00Z', reason: 'User suppressed' },
  { id: 'sup-2', businessName: 'Best Local Plumber', city: 'Austin, TX', dateSuppressed: '2025-06-27T09:15:00Z', reason: 'User suppressed' },
  { id: 'sup-3', businessName: 'Texas Legal Group', city: 'Dallas, TX', dateSuppressed: '2025-06-25T11:20:00Z', reason: 'User suppressed' },
  { id: 'sup-4', businessName: 'Mikes Auto Repair', city: 'Houston, TX', dateSuppressed: '2025-06-24T16:45:00Z', reason: 'User suppressed' },
  { id: 'sup-5', businessName: 'Downtown Dental', city: 'Seattle, WA', dateSuppressed: '2025-06-20T08:30:00Z', reason: 'User suppressed' },
  { id: 'sup-6', businessName: 'Elite Landscaping', city: 'Denver, CO', dateSuppressed: '2025-06-18T13:10:00Z', reason: 'User suppressed' },
  { id: 'sup-7', businessName: 'Sunset Bakery', city: 'Miami, FL', dateSuppressed: '2025-06-15T07:55:00Z', reason: 'User suppressed' },
  { id: 'sup-8', businessName: 'ProTech IT Solutions', city: 'San Jose, CA', dateSuppressed: '2025-06-10T10:05:00Z', reason: 'User suppressed' }
];

export const useSuppression = () => {
  const [data, setData] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    setIsLoading(true);
    const timer = setTimeout(() => {
      setData(mockSuppressions);
      setIsLoading(false);
    }, 300);

    return () => clearTimeout(timer);
  }, []);

  const unsuppress = (id) => {
    setData(prev => prev.filter(item => item.id !== id));
  };

  const clearAll = () => {
    setData([]);
  };

  return { data, isLoading, unsuppress, clearAll };
};
