import React, { useState, useEffect, useMemo } from 'react';
import { useRules, useSaveRules } from '../hooks/useRules';
import { useLeads } from '../hooks/useLeads';
import Button from '../components/ui/Button';

const RuleCard = ({ rule, onUpdateWeight, onToggle }) => {
  return (
    <div style={{
      backgroundColor: 'var(--white)',
      border: 'var(--border)',
      padding: '24px',
      marginBottom: '16px',
      display: 'flex',
      flexDirection: 'column',
      gap: '16px'
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h3 style={{ fontFamily: 'var(--font-ui)', fontSize: '14px', fontWeight: '500', textTransform: 'uppercase', letterSpacing: '0.08em', margin: 0 }}>
          {rule.name}
        </h3>
        {/* Toggle Pill */}
        <button
          type="button"
          onClick={() => onToggle(rule.id)}
          style={{
            width: '40px',
            height: '20px',
            borderRadius: '9999px',
            border: 'none',
            padding: '2px',
            backgroundColor: rule.enabled ? 'rgba(232, 64, 64, 0.2)' : 'var(--gray-light)',
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            justifyContent: rule.enabled ? 'flex-end' : 'flex-start',
            transition: 'all 0.2s'
          }}
        >
          <div style={{
            width: '16px',
            height: '16px',
            borderRadius: '50%',
            backgroundColor: rule.enabled ? 'var(--red)' : 'var(--gray-mid)',
          }} />
        </button>
      </div>

      <p style={{ fontFamily: 'var(--font-body)', fontSize: '13px', color: 'var(--gray-mid)', margin: 0 }}>
        {rule.description}
      </p>

      {!rule.isSimpleMode && (
        <>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', marginTop: '8px' }}>
            <span style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: '500', textTransform: 'uppercase', letterSpacing: '0.1em' }}>
              POINT WEIGHT
            </span>
            <span style={{ fontFamily: 'var(--font-heading)', fontSize: '22px', fontWeight: 'bold', color: rule.enabled ? 'var(--black)' : 'var(--gray-mid)' }}>
              {rule.weight} pts
            </span>
          </div>

          {/* Slider */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
        <span style={{ fontFamily: 'var(--font-body)', fontSize: '11px', color: 'var(--gray-mid)' }}>Min: 0</span>
        <div style={{ flex: 1, position: 'relative', display: 'flex', alignItems: 'center', height: '16px' }}>
          <style>
            {`
              .brutalist-slider-${rule.id} {
                -webkit-appearance: none;
                width: 100%;
                background: transparent;
                position: relative;
                z-index: 2;
              }
              .brutalist-slider-${rule.id}:focus {
                outline: none;
              }
              .brutalist-slider-${rule.id}::-webkit-slider-thumb {
                -webkit-appearance: none;
                height: 16px;
                width: 16px;
                background: ${rule.enabled ? 'var(--red)' : 'var(--gray-light)'};
                border: ${rule.enabled ? '2px solid var(--black)' : '2px solid var(--gray-mid)'};
                cursor: pointer;
                margin-top: -6px;
              }
              .brutalist-slider-${rule.id}::-webkit-slider-runnable-track {
                width: 100%;
                height: 4px;
                cursor: pointer;
                background: transparent;
                border: none;
              }
              .brutalist-slider-${rule.id}:focus-visible::-webkit-slider-thumb {
                outline: 2px solid var(--red);
                outline-offset: 2px;
              }
            `}
          </style>
          {/* Custom Track Background */}
          <div style={{
            position: 'absolute',
            top: '6px',
            left: 0,
            right: 0,
            height: '4px',
            backgroundColor: 'var(--gray-light)',
            zIndex: 0
          }} />
          {/* Custom Track Fill */}
          <div style={{
            position: 'absolute',
            top: '6px',
            left: 0,
            width: `${rule.weight}%`,
            height: '4px',
            backgroundColor: rule.enabled ? 'var(--gold)' : 'var(--gray-light)',
            zIndex: 1
          }} />
          <input 
            type="range"
            min="0"
            max="100"
            step="1"
            value={rule.weight}
            disabled={!rule.enabled}
            onChange={(e) => onUpdateWeight(rule.id, parseInt(e.target.value, 10))}
            className={`brutalist-slider-${rule.id}`}
            role="slider"
            aria-valuenow={rule.weight}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label={`${rule.name} point weight`}
            aria-disabled={!rule.enabled}
          />
        </div>
        <span style={{ fontFamily: 'var(--font-body)', fontSize: '11px', color: 'var(--gray-mid)' }}>Max: 100</span>
      </div>
      </>
      )}
    </div>
  );
};

const SkeletonCard = () => (
  <div style={{
    height: '180px',
    backgroundColor: 'var(--gray-light)',
    marginBottom: '16px',
    animation: 'pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
    border: 'var(--border)'
  }} />
);

const PreviewTable = ({ rules, leads }) => {
  const [debouncedRules, setDebouncedRules] = useState(rules);
  const [isRecalculating, setIsRecalculating] = useState(false);

  useEffect(() => {
    setIsRecalculating(true);
    const timer = setTimeout(() => {
      setDebouncedRules(rules);
      setIsRecalculating(false);
    }, 300);
    return () => clearTimeout(timer);
  }, [rules]);

  // Map signals to rule IDs roughly
  const signalToRuleMap = {
    'Missing Website': 'no-website',
    'No Website': 'no-website',
    'Low Rating': 'low-rating',
    'Low Reviews': 'low-reviews',
    'No Contact Form': 'no-contact-form'
  };

  const previewData = useMemo(() => {
    if (!leads) return [];
    return leads.slice(0, 5).map(lead => {
      let newScore = 40; // base score for mock
      let hasMatchingRules = false;
      
      lead.signals.forEach(sig => {
        const mappedRuleId = signalToRuleMap[sig];
        const activeRule = debouncedRules.find(r => r.id === mappedRuleId && r.enabled);
        if (activeRule) {
          newScore += activeRule.weight;
          hasMatchingRules = true;
        }
      });
      // Cap at 100
      newScore = Math.min(newScore, 100);
      
      // If none match, mock it so there is some variance or just use newScore
      if (!hasMatchingRules && debouncedRules.some(r => r.enabled)) {
         // random variation for preview purpose if it doesn't map perfectly
         newScore = lead.score; 
      }

      return {
        ...lead,
        newScore,
        delta: newScore - lead.score
      };
    });
  }, [debouncedRules, leads]);

  const anyEnabled = debouncedRules.some(r => r.enabled);

  return (
    <div style={{ marginTop: '48px', maxWidth: '720px' }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: '16px', marginBottom: '16px' }}>
        <h2 style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: '500', textTransform: 'uppercase', letterSpacing: '0.1em', margin: 0 }}>
          PREVIEW
        </h2>
        <span style={{ fontFamily: 'var(--font-body)', fontSize: '13px', color: 'var(--gray-mid)' }}>
          {isRecalculating ? 'Recalculating...' : 'How current weights would score your leads'}
        </span>
      </div>

      {!anyEnabled ? (
        <div style={{ padding: '32px', textAlign: 'center', backgroundColor: 'var(--white)', border: 'var(--border)', color: 'var(--gray-mid)', fontFamily: 'var(--font-body)', fontSize: '14px' }}>
          Enable at least one rule to see preview.
        </div>
      ) : (
        <div style={{ backgroundColor: 'var(--white)', border: 'var(--border)', overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
            <thead>
              <tr>
                <th style={{ padding: '12px 16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)', fontFamily: 'var(--font-ui)', fontSize: '12px', textTransform: 'uppercase' }}>Business Name</th>
                <th style={{ padding: '12px 16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)', fontFamily: 'var(--font-ui)', fontSize: '12px', textTransform: 'uppercase' }}>Current Score</th>
                <th style={{ padding: '12px 16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)', fontFamily: 'var(--font-ui)', fontSize: '12px', textTransform: 'uppercase' }}>New Score</th>
                <th style={{ padding: '12px 16px', borderBottom: 'var(--border)', backgroundColor: 'var(--gray-light)', fontFamily: 'var(--font-ui)', fontSize: '12px', textTransform: 'uppercase' }}>Delta</th>
              </tr>
            </thead>
            <tbody>
              {previewData.map(lead => (
                <tr key={lead.id} style={{ borderBottom: '1px solid var(--border)', height: '44px' }}>
                  <td style={{ padding: '0 16px', fontFamily: 'var(--font-body)', fontSize: '14px', fontWeight: 'bold' }}>{lead.name}</td>
                  <td style={{ padding: '0 16px', fontFamily: 'var(--font-heading)', fontSize: '16px' }}>{lead.score}</td>
                  <td style={{ padding: '0 16px', fontFamily: 'var(--font-heading)', fontSize: '16px', fontWeight: 'bold' }}>{lead.newScore}</td>
                  <td style={{ padding: '0 16px', fontFamily: 'var(--font-ui)', fontSize: '14px', fontWeight: 'bold' }}>
                    {lead.delta > 0 && <span style={{ color: 'var(--green)' }}>↑ {lead.delta}</span>}
                    {lead.delta < 0 && <span style={{ color: 'var(--red)' }}>↓ {Math.abs(lead.delta)}</span>}
                    {lead.delta === 0 && <span style={{ color: 'var(--gray-mid)' }}>—</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

const RulesPage = () => {
  const { data: fetchedRules, isLoading, isError, refetch } = useRules();
  const saveRules = useSaveRules();
  
  const [localRules, setLocalRules] = useState([]);
  const [toastMessage, setToastMessage] = useState(null);
  const [isSimpleMode, setIsSimpleMode] = useState(true);

  useEffect(() => {
    if (fetchedRules) {
      setLocalRules(fetchedRules);
    }
  }, [fetchedRules]);

  const { data: leadsData, isLoading: leadsLoading } = useLeads({}); 
  const leads = leadsData?.leads || [];

  const updateRuleWeight = (id, weight) => {
    setLocalRules(prev => prev.map(r => r.id === id ? { ...r, weight, points: weight } : r));
  };

  const toggleRule = (id) => {
    setLocalRules(prev => prev.map(r => r.id === id ? { ...r, enabled: !r.enabled } : r));
  };

  const resetRules = () => {
    if (fetchedRules) setLocalRules(fetchedRules);
  };

  const handleSave = () => {
    saveRules.mutate(localRules, {
      onSuccess: () => {
        setToastMessage('Rules saved successfully.');
        setTimeout(() => setToastMessage(null), 3000);
      }
    });
  };

  const enabledCount = localRules.filter(r => r.enabled).length;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', minHeight: 'calc(100vh - 48px)', position: 'relative', paddingBottom: '100px' }}>
      
      {toastMessage && (
        <div style={{
          position: 'fixed', bottom: '100px', left: '50%', transform: 'translateX(-50%)',
          backgroundColor: 'var(--green)', color: 'var(--white)', padding: '12px 24px',
          fontFamily: 'var(--font-ui)', fontSize: '14px', fontWeight: 'bold', zIndex: 2000,
          border: 'var(--border)', boxShadow: 'var(--shadow)'
        }}>
          {toastMessage}
        </div>
      )}
      
      <header style={{ marginBottom: '32px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', fontWeight: '800', textTransform: 'uppercase', margin: 0, color: 'var(--black)' }}>
            SCORING ENGINE
          </h1>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <span style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold' }}>SIMPLE MODE</span>
            <button
              type="button"
              onClick={() => setIsSimpleMode(!isSimpleMode)}
              style={{
                width: '40px',
                height: '20px',
                border: '2px solid var(--black)',
                borderRadius: '0px',
                padding: '2px',
                backgroundColor: isSimpleMode ? 'var(--red)' : 'var(--white)',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: isSimpleMode ? 'flex-end' : 'flex-start',
                transition: 'all 0.2s'
              }}
            >
              <div style={{
                width: '12px',
                height: '12px',
                backgroundColor: 'var(--black)',
              }} />
            </button>
          </div>
        </div>
        <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-mid)', margin: '4px 0 0 0' }}>
          Adjust signal weights. Preview impact in real-time.
        </p>
      </header>

      <div style={{ maxWidth: '720px' }}>
        {isLoading ? (
          <>
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
          </>
        ) : (
          localRules.map(rule => (
            <RuleCard 
              key={rule.id} 
              rule={{ ...rule, weight: rule.weight ?? rule.points, isSimpleMode }} 
              onUpdateWeight={updateRuleWeight} 
              onToggle={toggleRule} 
            />
          ))
        )}
      </div>

      {!isLoading && !leadsLoading && !isSimpleMode && (
        <PreviewTable rules={localRules} leads={leads} />
      )}

      {/* Roadmap Section */}
      <div style={{ marginTop: '48px', paddingBottom: '100px' }}>
        <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px', fontWeight: '800', textTransform: 'uppercase', marginBottom: '16px' }}>ROADMAP / COMING SOON</h2>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '24px' }}>
          
          <div className="roadmap-card roadmap-card--gold">
            <h3 style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold', letterSpacing: '0.1em' }}>PHASE 3</h3>
            <h4 style={{ fontFamily: 'var(--font-heading)', fontSize: '20px', fontWeight: '800', margin: '8px 0' }}>STRIPE BILLING</h4>
            <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-dark)', margin: 0 }}>Pay-per-scan credits and monthly subscription tiers.</p>
          </div>

          <div className="roadmap-card roadmap-card--red">
            <h3 style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold', letterSpacing: '0.1em' }}>PHASE 4</h3>
            <h4 style={{ fontFamily: 'var(--font-heading)', fontSize: '20px', fontWeight: '800', margin: '8px 0' }}>AI SYNTHESIS</h4>
            <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-dark)', margin: 0 }}>Dynamic score explanations and automated email outreach generation.</p>
          </div>

          <div className="roadmap-card roadmap-card--green">
            <h3 style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: 'bold', letterSpacing: '0.1em' }}>PHASE 5</h3>
            <h4 style={{ fontFamily: 'var(--font-heading)', fontSize: '20px', fontWeight: '800', margin: '8px 0' }}>LEAD ENRICHMENT</h4>
            <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-dark)', margin: 0 }}>Apollo/Hunter integration for deep contact email discovery.</p>
          </div>

        </div>
      </div>

      {/* Save Footer */}
      <div style={{
        position: 'fixed',
        bottom: 0,
        left: '150px', // width of sidebar
        right: 0,
        backgroundColor: 'var(--white)',
        borderTop: '4px solid var(--black)',
        padding: '16px 24px',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        zIndex: 50
      }}>
        <span style={{ fontFamily: 'var(--font-body)', fontSize: '13px', color: 'var(--gray-mid)' }}>
          {enabledCount} rules configured
        </span>
        <div style={{ display: 'flex', gap: '16px' }}>
          <Button variant="ghost" onClick={resetRules}>
            RESET TO DEFAULTS
          </Button>
          <Button variant="primary" onClick={handleSave} disabled={saveRules.isPending}>
            {saveRules.isPending ? 'SAVING...' : 'SAVE RULE CHANGES'}
          </Button>
        </div>
      </div>
      
    </div>
  );
};

export default RulesPage;
