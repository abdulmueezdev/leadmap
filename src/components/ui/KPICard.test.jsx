import React from 'react';
import { render, screen, act } from '@testing-library/react';
import KPICard from './KPICard';

describe('KPICard', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders label correctly', () => {
    render(<KPICard label="Total Leads" value={100} />);
    expect(screen.getByText('Total Leads')).toBeInTheDocument();
  });

  it('animates value from 0 to target', () => {
    // Mock requestAnimationFrame for tests
    let rAFCallback = null;
    vi.stubGlobal('requestAnimationFrame', (cb) => {
      rAFCallback = cb;
      return 1;
    });

    render(<KPICard label="Test" value={100} />);
    
    // Initially should be 0
    expect(screen.getByText('0')).toBeInTheDocument();
    
    // Trigger animation frame halfway
    act(() => {
      rAFCallback(400); // 400ms out of 800ms
    });
    
    // Should be > 0 and < 100
    const valueNode = screen.getByTestId('kpi-card').lastChild;
    const value = parseInt(valueNode.textContent, 10);
    expect(value).toBeGreaterThan(0);
    expect(value).toBeLessThan(100);

    // Trigger animation frame end
    act(() => {
      rAFCallback(800); // 800ms out of 800ms
    });
    
    // Should be exactly 100
    expect(screen.getByText('100')).toBeInTheDocument();
  });
});
