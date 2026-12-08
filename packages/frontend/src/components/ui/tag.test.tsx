import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { Tag, TagList } from './tag';

describe('Tag', () => {
  it('is read-only unless given a way to remove it', () => {
    render(<Tag>billing</Tag>);
    expect(screen.queryByRole('button')).toBeNull();
  });

  it('names the remove button after the tag it removes', () => {
    const onRemove = vi.fn();
    render(
      <Tag removeLabel="billing" onRemove={onRemove}>
        billing
      </Tag>,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Remove billing' }));
    expect(onRemove).toHaveBeenCalled();
  });

  it('truncates rather than pushing its container sideways', () => {
    render(<Tag>{'a'.repeat(70)}</Tag>);
    expect(screen.getByText('a'.repeat(70)).className).toContain('truncate');
  });
});

describe('TagList', () => {
  it('renders nothing at all when there are no tags', () => {
    const { container } = render(<TagList tags={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it('collapses the tail into an honest count, not a wall of chips', () => {
    // The fixture record with fourteen tags is why this exists: fourteen chips
    // on a card three-across is the card.
    const tags = Array.from({ length: 14 }, (_, i) => `tag-${i}`);
    render(<TagList tags={tags} max={3} />);
    expect(screen.getByText('tag-0')).toBeInTheDocument();
    expect(screen.queryByText('tag-3')).toBeNull();
    expect(screen.getByText('+11')).toBeInTheDocument();
  });

  it('names the hidden ones on hover rather than hiding them entirely', () => {
    render(<TagList tags={['a', 'b', 'c', 'd', 'e']} max={2} />);
    expect(screen.getByText('+3')).toHaveAttribute('title', 'c, d, e');
  });

  it('shows no overflow marker when everything fits', () => {
    render(<TagList tags={['a', 'b']} max={3} />);
    expect(screen.queryByText(/^\+/)).toBeNull();
  });
});
