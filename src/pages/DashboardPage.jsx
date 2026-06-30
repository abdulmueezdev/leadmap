import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useDashboardStats, useEmailVelocity, useConversionMass } from '../hooks/useDashboard';
import TopBar from '../components/layout/TopBar';
import Button from '../components/ui/Button';
import EmailVelocityChart from '../components/charts/EmailVelocityChart';
import ConversionMassChart from '../components/charts/ConversionMassChart';

const MOCK_STATS = {
  emailsGenerated: 84,
  emailsCopied: 61,
  leadsSuppressed: 38,
  exportsCreated: 7
};

const MOCK_VELOCITY = [
  {"date": "2025-06-01", "emails": 12},
  {"date": "2025-06-02", "emails": 15},
  {"date": "2025-06-03", "emails": 10},
  {"date": "2025-06-04", "emails": 22},
  {"date": "2025-06-05", "emails": 18},
  {"date": "2025-06-06", "emails": 30},
  {"date": "2025-06-07", "emails": 25},
];

const MOCK_MASS = [
  {"category": "Restaurants", "discovered": 45, "scored": 32},
  {"category": "Roofing", "discovered": 67, "scored": 51},
  {"category": "Plumbers", "discovered": 54, "scored": 40},
  {"category": "Lawyers", "discovered": 23, "scored": 18},
];

const AnimatedNumber = ({ end, duration = 800 }) => {
  const [count, setCount] = useState(0);

  useEffect(() => {
    let startTime = null;
    let animationFrame;

    const animate = (timestamp) => {
      if (!startTime) startTime = timestamp;
      const progress = timestamp - startTime;
      const percentage = Math.min(progress / duration, 1);
      
      const easeOutQuart = 1 - Math.pow(1 - percentage, 4);
      setCount(Math.floor(end * easeOutQuart));

      if (progress < duration) {
        animationFrame = requestAnimationFrame(animate);
      }
    };

    animationFrame = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(animationFrame);
  }, [end, duration]);

  return <span>{count}</span>;
};

const KPICard = ({ title, value, variant = 'default' }) => {
  let bgColor = 'var(--white)';
  let titleColor = 'var(--gray-dark)';
  let valueColor = 'var(--black)';
  let accentStyles = {};

  if (variant === 'red') {
    bgColor = 'var(--red)';
    titleColor = 'rgba(255, 255, 255, 0.8)';
    valueColor = 'var(--white)';
  } else if (variant === 'green') {
    bgColor = 'var(--green)';
    titleColor = 'var(--black)';
    valueColor = 'var(--black)';
  } else if (variant === 'red-accent') {
    valueColor = 'var(--red)';
    accentStyles = {
      position: 'absolute',
      width: '100%',
      height: '50%',
      bottom: 0,
      left: 0,
      backgroundColor: 'rgba(232, 64, 64, 0.1)',
      zIndex: 0
    };
  }

  return (
    <div style={{
      backgroundColor: bgColor,
      border: 'var(--border)',
      padding: '24px',
      display: 'flex',
      flexDirection: 'column',
      gap: '16px',
      position: 'relative',
      overflow: 'hidden'
    }}>
      {variant === 'red-accent' && <div style={accentStyles} />}
      <h3 style={{
        fontFamily: 'var(--font-ui)',
        fontSize: '12px',
        color: titleColor,
        textTransform: 'uppercase',
        letterSpacing: '0.05em',
        fontWeight: '600',
        zIndex: 1
      }}>{title}</h3>
      <div style={{
        fontFamily: 'var(--font-heading)',
        fontSize: '48px',
        fontWeight: 'bold',
        lineHeight: 1,
        color: valueColor,
        zIndex: 1
      }}>
        {value !== undefined ? <AnimatedNumber end={value} /> : '-'}
      </div>
    </div>
  );
};

const SkeletonCard = ({ height = '140px' }) => (
  <div style={{
    backgroundColor: 'var(--gray-light)',
    border: 'var(--border)',
    height,
    width: '100%',
    animation: 'pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite'
  }}>
    <style>
      {`
        @keyframes pulse {
          0%, 100% { opacity: 1; }
          50% { opacity: .5; }
        }
      `}
    </style>
  </div>
);

const DataError = ({ onRetry }) => (
  <div style={{
    border: '2px solid var(--red)',
    backgroundColor: 'var(--white)',
    padding: '16px',
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    gap: '12px',
    height: '100%'
  }}>
    <div style={{ fontFamily: 'var(--font-ui)', fontSize: '12px', fontWeight: '500', color: 'var(--red)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
      DATA UNAVAILABLE
    </div>
    <button onClick={onRetry} style={{
      background: 'none', border: '1px solid var(--black)', padding: '4px 12px', fontFamily: 'var(--font-ui)', fontSize: '10px', fontWeight: 'bold', cursor: 'pointer', textTransform: 'uppercase'
    }}>
      RETRY
    </button>
  </div>
);

const DashboardPage = () => {
  const navigate = useNavigate();
  const [days, setDays] = useState(30);

  const { data: statsData, isLoading: statsLoading, isError: statsError, refetch: refetchStats } = useDashboardStats();
  const { data: velocityData, isLoading: velocityLoading, isError: velocityError, refetch: refetchVelocity } = useEmailVelocity(days);
  const { data: massData, isLoading: massLoading, isError: massError, refetch: refetchMass } = useConversionMass();

  let stats = statsError ? MOCK_STATS : statsData;
  let velocity = velocityError ? MOCK_VELOCITY : velocityData;
  let mass = massError ? MOCK_MASS : massData;

  // Apply mock data filtering based on 'days' state
  if (velocityError) {
    if (days === 7) velocity = MOCK_VELOCITY.slice(-3); // show fewer points
    else if (days === 30) velocity = MOCK_VELOCITY;
    else if (days >= 90) velocity = [...MOCK_VELOCITY, { "date": "2025-06-08", "emails": 40 }]; // show more
  }
  
  if (massError) {
    if (days === 7) mass = MOCK_MASS.map(m => ({ ...m, discovered: Math.floor(m.discovered / 2), scored: Math.floor(m.scored / 2) }));
    else if (days === 30) mass = MOCK_MASS;
    else if (days >= 90) mass = MOCK_MASS.map(m => ({ ...m, discovered: m.discovered * 2, scored: m.scored * 2 }));
  }

  const isAnyError = statsError || velocityError || massError;

  const handleDaysChange = (e) => {
    const val = e.target.value;
    if (val === 'Last 7 Days') setDays(7);
    else if (val === 'Last 30 Days') setDays(30);
    else if (val === 'Last 90 Days') setDays(90);
    else if (val === 'All Time') setDays(365);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
      <TopBar showMockBadge={isAnyError} />
      
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: '16px' }}>
        <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '48px', textTransform: 'uppercase', margin: 0, lineHeight: 1 }}>
          PIPELINE KINETICS
        </h1>
        <div style={{ display: 'flex', gap: '16px', alignItems: 'center' }}>
          <select 
            onChange={handleDaysChange}
            defaultValue="Last 30 Days"
            style={{
              height: '44px',
              backgroundColor: 'var(--white)',
              border: 'var(--border)',
              borderRadius: 0,
              padding: '0 16px',
              fontFamily: 'var(--font-ui)',
              fontSize: '12px',
              fontWeight: 'bold',
              textTransform: 'uppercase',
              outline: 'none',
              cursor: 'pointer'
            }}
          >
            <option>Last 7 Days</option>
            <option>Last 30 Days</option>
            <option>Last 90 Days</option>
            <option>All Time</option>
          </select>
          <Button variant="outline" onClick={() => navigate('/exports')} style={{ height: '44px' }}>
            EXPORT REPORT
          </Button>
        </div>
      </header>

      {/* KPI Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '24px' }}>
        {statsLoading ? (
          <>
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
          </>
        ) : (
          <>
            <KPICard title="Total Leads Discovered" value={stats?.totalLeadsDiscovered} variant="default" />
            <KPICard title="Average Lead Score" value={stats?.averageLeadScore} variant="red" />
            <KPICard title="High Priority Leads" value={stats?.highPriorityLeads} variant="red-accent" />
            <KPICard title="Emails Generated" value={stats?.emailsGenerated} variant="green" />
          </>
        )}
      </div>

      {/* Charts Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(400px, 1fr))', gap: '24px' }}>
        {/* Email Velocity Chart */}
        <div style={{
          backgroundColor: 'var(--white)',
          border: 'var(--border)',
          padding: '24px',
          display: 'flex',
          flexDirection: 'column',
          gap: '24px'
        }}>
          <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px', textTransform: 'uppercase', margin: 0 }}>
            Email Velocity
          </h2>
          {velocityLoading ? (
            <SkeletonCard height="300px" />
          ) : velocityError && !velocity ? (
            <div style={{ height: '300px' }}><DataError onRetry={refetchVelocity} /></div>
          ) : (
            <EmailVelocityChart data={velocity} />
          )}
        </div>

        {/* Conversion Mass Chart */}
        <div style={{
          backgroundColor: 'var(--white)',
          border: 'var(--border)',
          padding: '24px',
          display: 'flex',
          flexDirection: 'column',
          gap: '24px'
        }}>
          <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px', textTransform: 'uppercase', margin: 0 }}>
            Conversion Mass
          </h2>
          {massLoading ? (
            <SkeletonCard height="300px" />
          ) : massError && !mass ? (
            <div style={{ height: '300px' }}><DataError onRetry={refetchMass} /></div>
          ) : (
            <ConversionMassChart data={mass} />
          )}
        </div>
      </div>
    </div>
  );
};

export default DashboardPage;
