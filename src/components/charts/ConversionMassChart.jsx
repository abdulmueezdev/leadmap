import React from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

const ConversionMassChart = ({ data }) => {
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
        <BarChart data={data} layout="vertical" margin={{ top: 10, right: 30, left: 20, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="var(--gray-light)" />
          <XAxis type="number" axisLine={false} tickLine={false} tick={{ fontFamily: 'var(--font-ui)', fontSize: 12, fill: 'var(--gray-dark)' }} />
          <YAxis dataKey="category" type="category" axisLine={false} tickLine={false} tick={{ fontFamily: 'var(--font-ui)', fontSize: 12, fill: 'var(--black)', fontWeight: 'bold' }} width={80} />
          <Tooltip 
            contentStyle={{ backgroundColor: 'var(--white)', border: 'var(--border)', borderRadius: 0, fontFamily: 'var(--font-ui)' }}
            cursor={{ fill: 'var(--gray-light)' }}
          />
          <Bar dataKey="discovered" fill="var(--gray-mid)" barSize={12} stackId="a" />
          <Bar dataKey="scored" fill="var(--black)" barSize={12} stackId="a" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
};

export default ConversionMassChart;
