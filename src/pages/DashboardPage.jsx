import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useDashboardStats } from '../hooks/useDashboard';
import TopBar from '../components/layout/TopBar';
import Button from '../components/ui/Button';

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
  <div className="skeleton skeleton--box" style={{ height }} />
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
  const statsQuery = useDashboardStats();
  const stats = statsQuery.data;
  const statsLoading = statsQuery.isLoading;
  const statsError = statsQuery.isError;
  const refetchStats = statsQuery.refetch;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
      <TopBar />
      
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: '16px' }}>
        <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '48px', textTransform: 'uppercase', margin: 0, lineHeight: 1 }}>
          PIPELINE KINETICS
        </h1>
        <div style={{ display: 'flex', gap: '16px', alignItems: 'center' }}>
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
        ) : statsError ? (
          <div style={{ gridColumn: '1 / -1' }}><DataError onRetry={refetchStats} /></div>
        ) : (
          <>
            <KPICard title="Total Leads Discovered" value={stats?.totalLeadsDiscovered} variant="default" />
            <KPICard title="Average Lead Score" value={stats?.averageLeadScore} variant="red" />
            <KPICard title="High Priority Leads" value={stats?.highPriorityLeads} variant="red-accent" />
            <KPICard title="Outreach Drafts Saved" value={stats?.emailsGenerated} variant="green" />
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
          <div style={{ height: '300px', display: 'grid', placeItems: 'center', textAlign: 'center', color: 'var(--gray-mid)' }}>Email sending is not tracked in this phase.</div>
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
          <div style={{ height: '300px', display: 'grid', placeItems: 'center', textAlign: 'center', color: 'var(--gray-mid)' }}>Conversion history is not recorded yet.</div>
        </div>
      </div>
    </div>
  );
};

export default DashboardPage;
