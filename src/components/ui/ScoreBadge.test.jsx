import React from 'react';
import { render, screen } from '@testing-library/react';
import ScoreBadge from './ScoreBadge';

describe('ScoreBadge', () => {
  it('renders a high score with pulse animation class', () => {
    render(<ScoreBadge score={85} />);
    const badge = screen.getByTestId('score-badge');
    expect(badge).toHaveTextContent('85');
    expect(badge).toHaveTextContent('HIGH');
    expect(badge).toHaveClass('score-badge--high');
  });

  it('renders a medium score without pulse animation class', () => {
    render(<ScoreBadge score={60} />);
    const badge = screen.getByTestId('score-badge');
    expect(badge).toHaveTextContent('60');
    expect(badge).toHaveTextContent('MED');
    expect(badge).not.toHaveClass('score-badge--high');
  });

  it('renders a low score without pulse animation class', () => {
    render(<ScoreBadge score={20} />);
    const badge = screen.getByTestId('score-badge');
    expect(badge).toHaveTextContent('20');
    expect(badge).toHaveTextContent('LOW');
    expect(badge).not.toHaveClass('score-badge--high');
  });
});
