import React from 'react';
import { render, screen } from '@testing-library/react';
import ScoreBadge from './ScoreBadge';

describe('ScoreBadge', () => {
  it('renders a high score with pulse animation class', () => {
    render(<ScoreBadge score={85} />);
    const badge = screen.getByTestId('score-badge');
    expect(badge).toHaveTextContent('85');
    expect(badge).toHaveAccessibleName('High score 85');
    expect(badge).toHaveClass('score-badge--high');
  });

  it('renders a medium score without pulse animation class', () => {
    render(<ScoreBadge score={60} />);
    const badge = screen.getByTestId('score-badge');
    expect(badge).toHaveTextContent('60');
    expect(badge).toHaveAccessibleName('Medium score 60');
    expect(badge).not.toHaveClass('score-badge--high');
  });

  it('renders a low score without pulse animation class', () => {
    render(<ScoreBadge score={20} />);
    const badge = screen.getByTestId('score-badge');
    expect(badge).toHaveTextContent('20');
    expect(badge).toHaveAccessibleName('Low score 20');
    expect(badge).not.toHaveClass('score-badge--high');
  });

  it('labels an unavailable score without displaying a fabricated value', () => {
    render(<ScoreBadge score={null} />);
    expect(screen.getByTestId('score-badge')).toHaveTextContent('—');
    expect(screen.getByTestId('score-badge')).toHaveAccessibleName('Unknown score');
  });
});
