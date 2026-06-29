import { useState, useEffect } from 'react';

// TODO: Replace with API call
const mockSettings = {
  account: {
    displayName: 'Abdulmueez',
    email: 'abdulmueez@example.com'
  },
  scanDefaults: {
    targetNiche: 'roofers',
    targetCity: 'Chicago, IL',
    mockDataMode: true
  },
  outreach: {
    tone: 'Professional',
    name: 'Abdulmueez',
    serviceOffering: "I build high-converting websites for local businesses that don't have an online presence."
  }
};

export const useSettings = () => {
  const [settings, setSettings] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    setIsLoading(true);
    const timer = setTimeout(() => {
      setSettings(mockSettings);
      setIsLoading(false);
    }, 300);

    return () => clearTimeout(timer);
  }, []);

  const saveSection = (section, newValues) => {
    return new Promise((resolve) => {
      setTimeout(() => {
        setSettings(prev => ({
          ...prev,
          [section]: { ...prev[section], ...newValues }
        }));
        resolve();
      }, 400);
    });
  };

  const clearSuppressed = () => {
    return new Promise((resolve) => {
      setTimeout(resolve, 600);
    });
  };

  const deleteAllData = () => {
    return new Promise((resolve) => {
      setTimeout(resolve, 1000);
    });
  };

  return { settings, isLoading, saveSection, clearSuppressed, deleteAllData };
};
