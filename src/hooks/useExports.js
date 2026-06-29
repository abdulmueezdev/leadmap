import { useState, useEffect } from 'react';

// TODO: Replace with API call
const mockExports = [
  { id: 4, filter: 'All · Score ≥50', scan: 'All Scans', date: '2025-06-28T10:00:00Z', status: 'READY', includeDrafts: true },
  { id: 3, filter: 'Roofers · Chicago', scan: 'Roofers · Chicago', date: '2025-06-26T14:30:00Z', status: 'READY', includeDrafts: false },
  { id: 2, filter: 'All', scan: 'All Scans', date: '2025-06-24T09:00:00Z', status: 'PENDING', includeDrafts: true, pendingSince: Date.now() - 10000 },
  { id: 1, filter: 'Plumbers · Austin', scan: 'Plumbers · Austin', date: '2025-06-20T16:45:00Z', status: 'FAILED', includeDrafts: true },
];

export const useExports = () => {
  const [exportsList, setExportsList] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [toastMessage, setToastMessage] = useState(null);

  useEffect(() => {
    setIsLoading(true);
    const timer = setTimeout(() => {
      setExportsList(mockExports);
      setIsLoading(false);
    }, 300);

    return () => clearTimeout(timer);
  }, []);

  // Polling simulation
  useEffect(() => {
    const hasPending = exportsList.some(e => e.status === 'PENDING');
    if (!hasPending) return;

    const interval = setInterval(() => {
      setExportsList(prev => {
        let changed = false;
        const newList = prev.map(exp => {
          if (exp.status === 'PENDING') {
            const since = exp.pendingSince || Date.now();
            if (Date.now() - since >= 15000) {
              changed = true;
              setToastMessage(\`Export #\${exp.id} is ready for download.\`);
              return { ...exp, status: 'READY' };
            }
          }
          return exp;
        });
        return changed ? newList : prev;
      });
    }, 5000);

    return () => clearInterval(interval);
  }, [exportsList]);

  const requestExport = (filter, scan, includeDrafts) => {
    return new Promise((resolve) => {
      setTimeout(() => {
        const newId = exportsList.length > 0 ? Math.max(...exportsList.map(e => e.id)) + 1 : 1;
        const newExport = {
          id: newId,
          filter,
          scan,
          date: new Date().toISOString(),
          status: 'PENDING',
          includeDrafts,
          pendingSince: Date.now()
        };
        setExportsList(prev => [newExport, ...prev]);
        resolve(newId);
      }, 600);
    });
  };

  const retryExport = (id) => {
    setExportsList(prev => prev.map(exp => {
      if (exp.id === id) {
        return { ...exp, status: 'PENDING', pendingSince: Date.now() };
      }
      return exp;
    }));
  };

  return { exportsList, isLoading, requestExport, retryExport, toastMessage, setToastMessage };
};
