import React, { useEffect, useState } from 'react';
import { AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { useNavigate } from 'react-router-dom';
import { useDashboard } from '../hooks/useDashboard';
import TopBar from '../components/layout/TopBar';
import Button from '../components/ui/Button';

const AnimatedNumber = ({ end, duration = 1000 }) => {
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
        <AnimatedNumber end={value} />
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

const DashboardPage = () => {
  const { data, isLoading } = useDashboard();
  const navigate = useNavigate();

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
      <TopBar />
      
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: '16px' }}>
        <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '48px', textTransform: 'uppercase', margin: 0, lineHeight: 1 }}>
          PIPELINE KINETICS
        </h1>
        <div style={{ display: 'flex', gap: '16px', alignItems: 'center' }}>
          <select 
            onChange={(e) => console.log('Fetch data for:', e.target.value)}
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
        {isLoading ? (
          <>
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
          </>
        ) : (
          <>
            <KPICard title="Emails Generated" value={data.kpis.emailsGenerated} variant="default" />
            <KPICard title="Emails Copied" value={data.kpis.emailsCopied} variant="red" />
            <KPICard title="Leads Suppressed" value={data.kpis.leadsSuppressed} variant="red-accent" />
            <KPICard title="Exports Created" value={data.kpis.exportsCreated} variant="green" />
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
          {isLoading ? (
            <SkeletonCard height="300px" />
          ) : (
            <div style={{ height: '300px', width: '100%' }}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.emailVelocity} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <defs>
                    <linearGradient id="colorVelocity" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="var(--red)" stopOpacity={0.3}/>
                      <stop offset="95%" stopColor="var(--red)" stopOpacity={0}/>
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--gray-light)" />
                  <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fontFamily: 'var(--font-ui)', fontSize: 12, fill: 'var(--gray-dark)' }} />
                  <YAxis axisLine={false} tickLine={false} tick={{ fontFamily: 'var(--font-ui)', fontSize: 12, fill: 'var(--gray-dark)' }} />
                  <Tooltip 
                    contentStyle={{ backgroundColor: 'var(--white)', border: 'var(--border)', borderRadius: 0, fontFamily: 'var(--font-ui)' }}
                    itemStyle={{ color: 'var(--red)', fontWeight: 'bold' }}
                  />
                  <Area type="monotone" dataKey="velocity" stroke="var(--red)" strokeWidth={3} fillOpacity={1} fill="url(#colorVelocity)" activeDot={{ r: 6, fill: 'var(--green)', stroke: 'var(--white)', strokeWidth: 2 }} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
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
          {isLoading ? (
            <SkeletonCard height="300px" />
          ) : (
            <div style={{ height: '300px', width: '100%' }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.conversionMass} layout="vertical" margin={{ top: 10, right: 30, left: 20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="var(--gray-light)" />
                  <XAxis type="number" axisLine={false} tickLine={false} tick={{ fontFamily: 'var(--font-ui)', fontSize: 12, fill: 'var(--gray-dark)' }} />
                  <YAxis dataKey="name" type="category" axisLine={false} tickLine={false} tick={{ fontFamily: 'var(--font-ui)', fontSize: 12, fill: 'var(--black)', fontWeight: 'bold' }} width={80} />
                  <Tooltip 
                    contentStyle={{ backgroundColor: 'var(--white)', border: 'var(--border)', borderRadius: 0, fontFamily: 'var(--font-ui)' }}
                    cursor={{ fill: 'var(--gray-light)' }}
                  />
                  <Bar dataKey="mass" fill="var(--black)" barSize={24} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default DashboardPage;
