import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { ChatItem } from '../run';
import { AssistantBubble, ChatMessageList } from './ChatBubbles';

const ITEMS: ChatItem[] = [
  { id: 'u1', seq: 1, type: 'user', content: 'Ship the order' },
  { id: 't1', seq: 2, type: 'think', iteration: 1, summary: 'Checking the order status' },
  { id: 'a1', seq: 3, type: 'act', iteration: 1, actType: 'tool', target: 'todo_write' },
  {
    id: 'o1',
    seq: 4,
    type: 'observe',
    iteration: 1,
    // R2-F-010: this is what `_observe_summary` produces for a non-string
    // tool result — the exact shape that used to render raw in the panel.
    summary: '{"todos":[{"id":1,"text":"Check inventory","done":false}]}',
  },
  {
    id: 'g1',
    seq: 5,
    type: 'guardrail',
    rule: 'Refund promises',
    action: 'flag',
    detail: null,
    iteration: 1,
  },
  { id: 'a2', seq: 6, type: 'assistant', content: 'Your order has shipped.' },
];

describe('ChatMessageList trace collapse (R2-F-010)', () => {
  it('hides think/act/observe bubbles by default, behind a Show trace toggle', () => {
    render(<ChatMessageList items={ITEMS} />);

    expect(screen.getByText('Ship the order')).toBeInTheDocument();
    expect(screen.getByText('Your order has shipped.')).toBeInTheDocument();
    // Guardrail findings are not "raw internals" — always visible.
    expect(screen.getByText(/Refund promises/)).toBeInTheDocument();

    expect(screen.queryByText(/Checking the order status/)).not.toBeInTheDocument();
    expect(screen.queryByText('todo_write')).not.toBeInTheDocument();
    expect(screen.queryByText(/"todos":/)).not.toBeInTheDocument();

    expect(screen.getByRole('button', { name: 'Show trace (3 steps)' })).toBeInTheDocument();
  });

  it('reveals the trace on click, including the raw JSON summary, and can hide it again', () => {
    render(<ChatMessageList items={ITEMS} />);

    fireEvent.click(screen.getByRole('button', { name: 'Show trace (3 steps)' }));
    expect(screen.getByText(/Checking the order status/)).toBeInTheDocument();
    expect(screen.getByText('todo_write')).toBeInTheDocument();
    expect(screen.getByText(/"todos":/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Hide trace' }));
    expect(screen.queryByText(/Checking the order status/)).not.toBeInTheDocument();
  });

  it('shows no toggle at all when the transcript has no trace steps', () => {
    render(<ChatMessageList items={[{ id: 'u1', seq: 1, type: 'user', content: 'Hi' }]} />);
    expect(screen.queryByRole('button', { name: /Show trace/ })).not.toBeInTheDocument();
  });

  it('uses singular copy for exactly one hidden step', () => {
    render(
      <ChatMessageList
        items={[{ id: 't1', seq: 1, type: 'think', iteration: 1, summary: 'Thinking' }]}
      />,
    );
    expect(screen.getByRole('button', { name: 'Show trace (1 step)' })).toBeInTheDocument();
  });
});


describe('AssistantBubble citations (knowledge-plugins E2)', () => {
  it('marks cited [n] with its source and lists the sources, linking only http(s)', () => {
    const { container } = render(
      <AssistantBubble
        content="Five business days [1]. Not [4]."
        citations={[
          {
            n: 1,
            title: 'Refund policy',
            page: 2,
            uri: 'https://help.example.com/refunds',
            image_ref: 'javascript:alert(1)',
            snippet: 'Refunds are paid within five business days.',
          },
        ]}
      />,
    );
    const marker = container.querySelector('sup');
    expect(marker?.getAttribute('title')).toBe('Refund policy, p. 2');
    expect(container.textContent).toContain('Not [4].');
    expect(screen.getByText('1 source')).toBeTruthy();
    const hrefs = Array.from(container.querySelectorAll('a')).map((a) => a.getAttribute('href'));
    expect(hrefs).toEqual(['https://help.example.com/refunds']);
  });
});
