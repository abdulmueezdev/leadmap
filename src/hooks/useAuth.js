import { useState, useEffect } from 'react';

// Mock hook for initial development and testing
export const useAuth = () => {
  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Simulate initial loading
    const timer = setTimeout(() => {
      setSession({ user: { id: 'test-user', email: 'test@example.com' } });
      setLoading(false);
    }, 500);

    return () => clearTimeout(timer);
  }, []);

  return { session, loading };
};
