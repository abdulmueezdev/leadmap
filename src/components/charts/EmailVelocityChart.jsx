import React from 'react';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

const EmailVelocityChart = ({ data }) => {
  if (!data || data.length === 0) {
    return (
      <div style={{ height: '300px', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--gray-mid)', fontFamily: 'var(--font-ui)', fontSize: '12px', border: '1px dashed var(--gray-light)' }}>
        NO DATA AVAILABLE
      </div>
    );
  }

  return (
    <div style={{ height: '300px', width: '100%' }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
          <defs>
            <linearGradient id="colorVelocity" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="var(--red)" stopOpacity={0.3}/>
              <stop offset="95%" stopColor="var(--red)" stopOpacity={0}/>
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--gray-light)" />
          <XAxis dataKey="date" axisLine={false} tickLine={false} tick={{ fontFamily: 'var(--font-ui)', fontSize: 12, fill: 'var(--gray-dark)' }} />
          <YAxis axisLine={false} tickLine={false} tick={{ fontFamily: 'var(--font-ui)', fontSize: 12, fill: 'var(--gray-dark)' }} />
          <Tooltip 
            contentStyle={{ backgroundColor: 'var(--white)', border: 'var(--border)', borderRadius: 0, fontFamily: 'var(--font-ui)' }}
            itemStyle={{ color: 'var(--red)', fontWeight: 'bold' }}
          />
          <Area type="monotone" dataKey="emails" stroke="var(--red)" strokeWidth={3} fillOpacity={1} fill="url(#colorVelocity)" activeDot={{ r: 6, fill: 'var(--green)', stroke: 'var(--white)', strokeWidth: 2 }} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
};

export default EmailVelocityChart;
