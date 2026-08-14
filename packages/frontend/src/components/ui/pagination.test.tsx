import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { Pagination } from './pagination';

describe('Pagination', () => {
  it('marks the current page and only the current page', () => {
    render(<Pagination page={3} pageCount={12} onPageChange={() => {}} />);
    expect(screen.getByRole('button', { name: 'Page 3' })).toHaveAttribute(
      'aria-current',
      'page',
    );
    expect(screen.getByRole('button', { name: 'Page 1' })).not.toHaveAttribute(
      'aria-current',
    );
  });

  it('names itself so a screen reader can skip it', () => {
    render(<Pagination page={1} pageCount={4} onPageChange={() => {}} />);
    expect(screen.getByRole('navigation', { name: 'Pagination' })).toBeInTheDocument();
  });

  it('reports the page it was asked for', () => {
    const onPageChange = vi.fn();
    render(<Pagination page={3} pageCount={12} onPageChange={onPageChange} />);
    fireEvent.click(screen.getByRole('button', { name: 'Page 4' }));
    expect(onPageChange).toHaveBeenCalledWith(4);
  });

  it('steps with prev and next', () => {
    const onPageChange = vi.fn();
    render(<Pagination page={3} pageCount={12} onPageChange={onPageChange} />);
    fireEvent.click(screen.getByRole('button', { name: 'Next page' }));
    expect(onPageChange).toHaveBeenLastCalledWith(4);
    fireEvent.click(screen.getByRole('button', { name: 'Previous page' }));
    expect(onPageChange).toHaveBeenLastCalledWith(2);
  });

  it('does not fire when the click would not move', () => {
    const onPageChange = vi.fn();
    render(<Pagination page={3} pageCount={12} onPageChange={onPageChange} />);
    fireEvent.click(screen.getByRole('button', { name: 'Page 3' }));
    expect(onPageChange).not.toHaveBeenCalled();
  });

  it('disables the ends at the ends', () => {
    const { rerender } = render(
      <Pagination page={1} pageCount={12} onPageChange={() => {}} />,
    );
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Next page' })).toBeEnabled();

    rerender(<Pagination page={12} pageCount={12} onPageChange={() => {}} />);
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeEnabled();
    expect(screen.getByRole('button', { name: 'Next page' })).toBeDisabled();
  });

  it('counts records when it honestly can', () => {
    render(
      <Pagination page={3} pageCount={12} pageSize={20} total={237} onPageChange={() => {}} />,
    );
    expect(screen.getByText('Showing 41–60 of 237')).toBeInTheDocument();
  });

  it('says nothing about the total when it has not been told one', () => {
    // IA10/IA12: an unmeasured figure renders as nothing, never as a zero.
    render(<Pagination page={3} pageCount={12} onPageChange={() => {}} />);
    expect(screen.queryByText(/Showing/)).not.toBeInTheDocument();
  });

  it('stands down entirely for a single unmeasured page', () => {
    const { container } = render(
      <Pagination page={1} pageCount={1} onPageChange={() => {}} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it('still counts a single page when it knows the total', () => {
    render(
      <Pagination page={1} pageCount={1} pageSize={20} total={17} onPageChange={() => {}} />,
    );
    expect(screen.getByText('Showing 1–17 of 17')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Page 1' })).not.toBeInTheDocument();
  });

  it('hides the elision from assistive tech and from the tab order', () => {
    const { container } = render(
      <Pagination page={6} pageCount={40} onPageChange={() => {}} />,
    );
    const gaps = container.querySelectorAll('[aria-hidden="true"]');
    expect(gaps.length).toBeGreaterThan(0);
    gaps.forEach((gap) => expect(gap.tagName).not.toBe('BUTTON'));
  });

  it('clamps a page past the end instead of blanking', () => {
    // A filter can shrink the set under the page the caller is holding.
    render(<Pagination page={99} pageCount={12} onPageChange={() => {}} />);
    expect(screen.getByRole('button', { name: 'Page 12' })).toHaveAttribute(
      'aria-current',
      'page',
    );
  });

  it('locks every control while loading', () => {
    render(
      <Pagination page={3} pageCount={12} loading onPageChange={() => {}} />,
    );
    screen
      .getAllByRole('button')
      .forEach((button) => expect(button).toBeDisabled());
  });
});
