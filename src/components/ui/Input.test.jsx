import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import Input from './Input';

describe('Input', () => {
  it('associates its visible label with a keyboard-focusable field', () => {
    render(<Input label="Business name" placeholder="Enter a business name" />);
    const input = screen.getByRole('textbox', { name: 'Business name' });

    expect(screen.getByText('Business name')).toHaveAttribute('for', input.id);
    input.focus();
    expect(input).toHaveFocus();
    expect(input.id).toBeTruthy();
    expect(input.style.outline).toBe('');
  });

  it('preserves a caller-provided id', () => {
    render(<Input id="prospect-search" label="Search prospects" />);
    expect(screen.getByLabelText('Search prospects')).toHaveAttribute('id', 'prospect-search');
  });
});
