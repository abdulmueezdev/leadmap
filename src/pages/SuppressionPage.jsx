import React, { useState, useEffect } from 'react';
import { ShieldCheck } from 'lucide-react';
import { useSuppressionList, useUnsuppressLead, useClearAllSuppressions } from '../hooks/useSuppression';
import Button from '../components/ui/Button';

const formatDate = (isoString) => {
  const date = new Date(isoString);
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
};

const Modal = ({ isOpen, onClose, onConfirm, title, body }) => {
  if (!isOpen) return null;
  return (
    <div style={{
      position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.6)', 
      display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000,
      padding: '24px'
    }}>
      <div style={{
        backgroundColor: 'var(--white)', border: 'var(--border)', padding: '28px',
        maxWidth: '420px', width: '100%'
      }}>
        <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '18px', fontWeight: 'bold' }}>{title}</h2>
        <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-mid)', marginTop: '8px', marginBottom: '24px', lineHeight: 1.5 }}>
          {body}
        </p>
        <div style={{ display: 'flex', gap: '16px', justifyContent: 'flex-end' }}>
          <Button variant="outline" onClick={onClose} style={{ fontSize: '12px' }}>CANCEL</Button>
          <Button variant="ghost" style={{ color: 'var(--red)', fontSize: '12px' }} onClick={onConfirm}>CLEAR ALL</Button>
        </div>
      </div>
    </div>
  );
};

const Toast = ({ message, onClose }) => {
  useEffect(() => {
    const timer = setTimeout(onClose, 3000);
    return () => clearTimeout(timer);
  }, [onClose]);

  return (
    <div style={{
      position: 'fixed',
      bottom: '32px',
      left: '50%',
      transform: 'translateX(-50%)',
      backgroundColor: 'var(--green)',
      color: 'var(--white)',
      padding: '12px 24px',
      fontFamily: 'var(--font-ui)',
      fontSize: '14px',
      fontWeight: 'bold',
      zIndex: 2000,
      border: 'var(--border)',
      boxShadow: 'var(--shadow)'
    }}>
      {message}
    </div>
  );
};

const SkeletonTable = () => (
  <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)' }}>
    <table style={{ width: '100%', borderCollapse: 'collapse' }}>
      <thead>
        <tr>
          <th style={{ padding: '16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)', height: '48px' }} />
        </tr>
      </thead>
      <tbody>
        {[...Array(5)].map((_, i) => (
          <tr key={i} style={{ borderBottom: '1px solid var(--border)', height: '52px' }}>
            <td style={{ padding: '0 16px' }}>
              <div style={{
                height: '20px',
                width: '100%',
                backgroundColor: 'var(--gray-light)',
                animation: 'pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
              }} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  </div>
);

const SuppressionPage = () => {
  const { data: serverData = [], isLoading, isError } = useSuppressionList();
  const unsuppressLead = useUnsuppressLead();
  const clearAllSuppressions = useClearAllSuppressions();
  
  const [unsuppressing, setUnsuppressing] = useState(new Set());
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [toastMessage, setToastMessage] = useState(null);

  const [localData, setLocalData] = useState([]);
  
  useEffect(() => {
    if (serverData) {
      setLocalData(serverData);
    }
  }, [serverData]);

  const data = isError ? localData : serverData;

  const handleUnsuppress = (item) => {
    setUnsuppressing(prev => new Set([...prev, item.id]));
    
    if (isError) {
      setTimeout(() => {
        setToastMessage(`${item.businessName} restored to leads.`);
        setLocalData(prev => prev.filter(x => x.id !== item.id));
        setUnsuppressing(prev => {
          const next = new Set(prev);
          next.delete(item.id);
          return next;
        });
      }, 300);
      return;
    }

    unsuppressLead.mutate(item.id, {
      onSuccess: () => {
        setToastMessage(`${item.businessName} restored to leads.`);
        setUnsuppressing(prev => {
          const next = new Set(prev);
          next.delete(item.id);
          return next;
        });
      },
      onError: () => {
        setUnsuppressing(prev => {
          const next = new Set(prev);
          next.delete(item.id);
          return next;
        });
      }
    });
  };

  const handleClearAll = () => {
    setIsModalOpen(true);
  };

  const confirmClearAll = () => {
    if (isError) {
      setIsModalOpen(false);
      setToastMessage(`All suppressions cleared. ${localData.length} leads restored.`);
      setLocalData([]);
      return;
    }

    clearAllSuppressions.mutate(undefined, {
      onSuccess: (res) => {
        setIsModalOpen(false);
        setToastMessage(`All suppressions cleared. ${res.count || data.length} leads restored.`);
      }
    });
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px', position: 'relative' }}>
      
      {toastMessage && <Toast message={toastMessage} onClose={() => setToastMessage(null)} />}

      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '16px' }}>
        <div>
          <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', fontWeight: '800', textTransform: 'uppercase', color: 'var(--black)', margin: 0 }}>
            SUPPRESSION LIST
          </h1>
          <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-mid)', marginTop: '4px', marginBottom: 0 }}>
            {isLoading ? 'Loading...' : `${data.length} businesses excluded from future scans.`}
          </p>
        </div>
        {!isLoading && data.length > 0 && (
          <Button variant="ghost" style={{ color: 'var(--red)', fontSize: '12px' }} onClick={handleClearAll}>
            CLEAR ALL
          </Button>
        )}
      </header>

      {isLoading ? (
        <SkeletonTable />
      ) : isError && data.length === 0 ? (
        <div style={{ padding: '64px', textAlign: 'center', color: 'var(--red)', border: 'var(--border)', backgroundColor: 'var(--white)' }}>
          Failed to load suppressions.
        </div>
      ) : data.length === 0 ? (
        <div style={{ padding: '64px', textAlign: 'center', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '16px' }}>
          <ShieldCheck size={48} color="var(--gray-mid)" />
          <div>
            <h3 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px', color: 'var(--gray-mid)', margin: 0 }}>NO SUPPRESSIONS YET</h3>
            <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-mid)', marginTop: '8px' }}>
              Businesses you suppress will appear here. They'll be excluded from all future scans.
            </p>
          </div>
        </div>
      ) : (
        <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', overflowX: 'auto', maxHeight: 'calc(100vh - 200px)' }}>
          <style>
            {`
              table { width: 100%; border-collapse: collapse; text-align: left; }
              th { 
                font-family: var(--font-ui); font-size: 12px; font-weight: bold; 
                padding: 16px; border-bottom: var(--border); text-transform: uppercase;
                background-color: var(--white);
                position: sticky; top: 0; z-index: 10;
              }
              th::after {
                content: ''; position: absolute; left: 0; bottom: 0; width: 100%; border-bottom: var(--border);
              }
              td { 
                padding: 0 16px; 
                height: 52px;
                border-bottom: 1px solid var(--border); 
                font-family: var(--font-body); fontSize: 13px; color: var(--gray-mid);
              }
              td.business-name { font-weight: 500; font-size: 14px; color: var(--black); }
              tr:nth-child(even) { background-color: rgba(243, 244, 246, 0.5); }
              tr:hover { background-color: var(--gray-light); }
              .suppressing td {
                padding-top: 0; padding-bottom: 0; height: 0; opacity: 0;
                transition: all 0.3s ease-out;
                border-bottom: none;
              }
              .unsuppress-btn {
                background-color: var(--white);
                border: var(--border);
                color: var(--black);
                font-family: var(--font-ui);
                font-size: 11px;
                font-weight: 500;
                text-transform: uppercase;
                padding: 6px 12px;
                cursor: pointer;
                transition: background-color 0.2s;
              }
              .unsuppress-btn:hover { background-color: var(--gray-light); }
              .unsuppress-btn:focus-visible { outline: 2px solid var(--red); outline-offset: 2px; }
            `}
          </style>
          <table>
            <thead>
              <tr>
                <th>Business Name</th>
                <th>City</th>
                <th>Date Suppressed</th>
                <th>Reason</th>
                <th style={{ width: '120px', textAlign: 'right' }}>Action</th>
              </tr>
            </thead>
            <tbody>
              {data.map(item => (
                <tr key={item.id} className={unsuppressing.has(item.id) ? 'suppressing' : ''}>
                  <td className="business-name">
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: unsuppressing.has(item.id) ? 0 : '100%', display: 'flex', alignItems: 'center' }}>
                      {item.businessName}
                    </div>
                  </td>
                  <td>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: unsuppressing.has(item.id) ? 0 : '100%', display: 'flex', alignItems: 'center' }}>
                      {item.city}
                    </div>
                  </td>
                  <td>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: unsuppressing.has(item.id) ? 0 : '100%', display: 'flex', alignItems: 'center' }}>
                      {formatDate(item.dateSuppressed)}
                    </div>
                  </td>
                  <td>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: unsuppressing.has(item.id) ? 0 : '100%', display: 'flex', alignItems: 'center' }}>
                      {item.reason}
                    </div>
                  </td>
                  <td style={{ textAlign: 'right' }}>
                    <div style={{ transition: 'all 0.3s', overflow: 'hidden', height: unsuppressing.has(item.id) ? 0 : '100%', display: 'flex', alignItems: 'center', justifyContent: 'flex-end' }}>
                      <button className="unsuppress-btn" onClick={() => handleUnsuppress(item)}>UN-SUPPRESS</button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal 
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onConfirm={confirmClearAll}
        title="CLEAR ALL SUPPRESSIONS?"
        body={`This will restore all ${data.length} suppressed businesses to your leads list. They will reappear in future scans and table views.`}
      />

    </div>
  );
};

export default SuppressionPage;
