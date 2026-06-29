import { useState, useEffect } from 'react';

const DEFAULT_RULES = [
  { id: 'no-website', name: 'NO WEBSITE', description: 'Fires when a business has no website URL on record.', weight: 40, enabled: true },
  { id: 'low-rating', name: 'LOW RATING', description: 'Fires when Google rating is below 4.0 stars.', weight: 25, enabled: true },
  { id: 'low-reviews', name: 'LOW REVIEWS', description: 'Fires when total review count is below 20.', weight: 22, enabled: true },
  { id: 'no-contact-form', name: 'NO CONTACT FORM', description: 'Fires when no contact form is detected on website.', weight: 13, enabled: false },
];

export const useRules = () => {
  const [rules, setRules] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    setIsLoading(true);
    const timer = setTimeout(() => {
      setRules(DEFAULT_RULES);
      setIsLoading(false);
    }, 300);

    return () => clearTimeout(timer);
  }, []);

  const updateRuleWeight = (id, newWeight) => {
    setRules(prev => prev.map(r => r.id === id ? { ...r, weight: newWeight } : r));
  };

  const toggleRule = (id) => {
    setRules(prev => prev.map(r => r.id === id ? { ...r, enabled: !r.enabled } : r));
  };

  const resetRules = () => {
    setRules(DEFAULT_RULES);
  };

  return { rules, isLoading, updateRuleWeight, toggleRule, resetRules, defaultRules: DEFAULT_RULES };
};
