import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useProspectDashboard } from '../hooks/useProspects';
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
  const prospectQuery = useProspectDashboard();
  const pipeline = prospectQuery.data;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
      <TopBar />
      
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: '16px' }}>
        <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '48px', textTransform: 'uppercase', margin: 0, lineHeight: 1 }}>
          YOUR WORKSPACE
        </h1>
        <div style={{ display: 'flex', gap: '16px', alignItems: 'center' }}>
          <Button variant="outline" onClick={() => navigate('/discover')} style={{ height: '44px' }}>DISCOVER BUSINESSES</Button>
          <Button onClick={() => navigate('/prospects')} style={{ height: '44px' }}>OPEN PROSPECTS</Button>
        </div>
      </header>

      {/* KPI Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '24px' }}>
        {prospectQuery.isLoading ? (
          <>
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
          </>
        ) : prospectQuery.isError ? (
          <div style={{ gridColumn: '1 / -1' }}><DataError onRetry={prospectQuery.refetch} /></div>
        ) : (
          <>
            <KPICard title="Active prospects" value={pipeline?.active_prospects ?? 0} variant="default" />
            <KPICard title="Research in progress" value={pipeline?.research_in_progress ?? 0} variant="red" />
            <KPICard title="Due follow-ups" value={pipeline?.due_follow_ups ?? 0} variant="red-accent" />
            <KPICard title="Evidence-qualified opportunities" value={pipeline?.evidence_qualified_opportunities ?? 0} variant="green" />
          </>
        )}
      </div>

      <section aria-labelledby="stage-summary-heading" style={{ background: 'var(--white)', border: 'var(--border)', padding: '24px', display: 'grid', gap: '16px' }}>
        <header style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
          <div><h2 id="stage-summary-heading" style={{ margin: 0, fontFamily: 'var(--font-heading)' }}>PIPELINE BY STAGE</h2><small>Counts reflect your active workspace. Stages are recorded manually.</small></div>
          <Link to="/prospects">View all prospects</Link>
        </header>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          {Object.entries(pipeline?.stage_counts || {}).map(([stage, count]) => <Link key={stage} to={`/prospects?stage=${encodeURIComponent(stage)}`}
            style={{ border: 'var(--border)', padding: '10px 12px', color: 'inherit', minWidth: '145px' }}>
            <strong>{count}</strong><br />{stage.replaceAll('_', ' ')}
          </Link>)}
        </div>
      </section>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '24px' }}>
        <section aria-labelledby="follow-up-heading" style={{ background: 'var(--white)', border: 'var(--border)', padding: '24px', display: 'grid', gap: '12px', alignContent: 'start' }}>
          <h2 id="follow-up-heading" style={{ margin: 0, fontFamily: 'var(--font-heading)' }}>DUE & UPCOMING FOLLOW-UPS</h2>
          <Link to="/prospects?follow_up=due">{pipeline?.due_follow_ups ?? 0} due or overdue · {pipeline?.overdue_follow_ups ?? 0} overdue</Link>
          {[...(pipeline?.due_items || []), ...(pipeline?.upcoming_items || [])].map((item) => <div key={item.id} style={{ borderTop: '1px solid var(--gray-light)', paddingTop: '8px' }}>
            <Link to={`/leads/${item.place_id}`}>{item.business_name}</Link><br />
            <small>{item.stage.replaceAll('_', ' ')} · {new Date(item.follow_up_at).toLocaleString()}</small>
          </div>)}
          {!pipeline?.due_items?.length && !pipeline?.upcoming_items?.length && <p style={{ margin: 0 }}>No follow-ups are due or scheduled in the next seven days.</p>}
        </section>
        <section aria-labelledby="recent-activity-heading" style={{ background: 'var(--white)', border: 'var(--border)', padding: '24px', display: 'grid', gap: '12px', alignContent: 'start' }}>
          <h2 id="recent-activity-heading" style={{ margin: 0, fontFamily: 'var(--font-heading)' }}>RECENT ACTIVITY</h2>
          {(pipeline?.recent_activity || []).map((event) => <div key={event.id} style={{ borderTop: '1px solid var(--gray-light)', paddingTop: '8px' }}>
            <Link to={`/leads/${event.place_id}`}>{event.business_name}</Link><br />
            <small>{event.event_type.replaceAll('_', ' ')} · {new Date(event.created_at).toLocaleString()} · your entry</small>
          </div>)}
          {!pipeline?.recent_activity?.length && <p style={{ margin: 0 }}>No prospect activity yet. Saved prospects and your updates will appear here.</p>}
        </section>
      </div>
    </div>
  );
};

export default DashboardPage;
