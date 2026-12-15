import React from 'react';
import { render, screen, act } from '@testing-library/react';
import KPICard from './KPICard';

describe('KPICard', () => {
  it('renders label correctly', () => {
    render(<KPICard label="Total Leads" value={100} />);
    expect(screen.getByText('Total Leads')).toBeInTheDocument();
  });

  it('animates value from 0 to target', () => {
    const frames = [];
    let nextId = 0;
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback) => {
      frames.push(callback);
      nextId += 1;
      return nextId;
    });
    vi.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => {});

    render(<KPICard label="Test" value={100} />);
    expect(screen.getByText('0')).toBeInTheDocument();

    act(() => {
      frames.shift()(0);
    });

    act(() => {
      frames.shift()(800);
    });

    expect(screen.getByText('100')).toBeInTheDocument();
  });
});
