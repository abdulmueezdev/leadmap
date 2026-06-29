import React, { useEffect, useState } from 'react';
import { AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { useDashboard } from '../hooks/useDashboard';

const AnimatedNumber = ({ end, duration = 1000 }) => {
  const [count, setCount] = useState(0);

  useEffect(() => {
    let startTime = null;
    let animationFrame;

    const animate = (timestamp) => {
      if (!startTime) startTime = timestamp;
      const progress = timestamp - startTime;
      const percentage = Math.min(progress / duration, 1);
      
      // Easing out function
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

const KPICard = ({ title, value }) => (
  <div style={{
    backgroundColor: 'var(--white)',
    border: 'var(--border)',
    padding: '24px',
    display: 'flex',
    flexDirection: 'column',
    gap: '16px'
  }}>
    <h3 style={{
      fontFamily: 'var(--font-ui)',
      fontSize: '12px',
      color: 'var(--gray-dark)',
      textTransform: 'uppercase',
      letterSpacing: '0.05em',
      fontWeight: '600'
    }}>{title}</h3>
    <div style={{
      fontFamily: 'var(--font-heading)',
      fontSize: '48px',
      fontWeight: 'bold',
      lineHeight: 1,
      color: 'var(--red)'
    }}>
      <AnimatedNumber end={value} />
    </div>
  </div>
);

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

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
      <header>
        <h1 style={{ fontFamily: 'var(--font-heading)', fontSize: '48px', textTransform: 'uppercase' }}>
          PIPELINE KINETICS
        </h1>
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
            <KPICard title="Emails Generated" value={data.kpis.emailsGenerated} />
            <KPICard title="Emails Copied" value={data.kpis.emailsCopied} />
            <KPICard title="Leads Suppressed" value={data.kpis.leadsSuppressed} />
            <KPICard title="Exports Created" value={data.kpis.exportsCreated} />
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
          <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px', textTransform: 'uppercase' }}>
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
          <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px', textTransform: 'uppercase' }}>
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
