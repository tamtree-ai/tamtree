import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { InspectorShell, linkedStepId, stepLink } from './InspectorShell';

describe('InspectorShell', () => {
  it('draws the title, the tabs in the order given, and the three tools', () => {
    const onTabChange = vi.fn();
    render(
      <InspectorShell
        label="http"
        title="http"
        subtitle="Run › http"
        tabs={[
          { value: 'input', label: 'Input' },
          { value: 'output', label: 'Output' },
        ]}
        tab="output"
        onTabChange={onTabChange}
        link={() => 'https://example.test/?run=r&step=http'}
      >
        <p>body</p>
      </InspectorShell>,
    );
    expect(screen.getByRole('region', { name: 'http' })).toBeInTheDocument();
    expect(screen.getByText('Run › http')).toBeInTheDocument();
    expect(screen.getAllByRole('tab').map((tab) => tab.textContent)).toEqual(['Input', 'Output']);
    expect(screen.getByRole('button', { name: /Copy/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Link/ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Find' }));
    expect(screen.getByRole('textbox', { name: 'Find in this step' })).toBeInTheDocument();
    fireEvent.mouseDown(screen.getByRole('tab', { name: 'Input' }), { button: 0 });
    expect(onTabChange).toHaveBeenCalledWith('input');
  });

  it('keeps the tools on a row with no tabs, and leaves Link out without a link', () => {
    render(
      <InspectorShell label="This run" title="This run" tabs={[]} tab="output" onTabChange={vi.fn()}>
        <p>body</p>
      </InspectorShell>,
    );
    expect(screen.queryByRole('tablist')).toBeNull();
    expect(screen.getByRole('button', { name: 'Find' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Link/ })).toBeNull();
  });
});

describe('step links', () => {
  it('round-trips: a link made for a run names its step for that run only', () => {
    const href = stepLink('https://example.test/flows/f/edit?run=old&node=x', 'r1', 'loop:0.fmt');
    const search = new URL(href).search;
    expect(new URL(href).searchParams.get('node')).toBeNull();
    expect(linkedStepId('r1', search)).toBe('loop:0.fmt');
    expect(linkedStepId('r2', search)).toBeNull();
    expect(linkedStepId(null, search)).toBeNull();
  });
});
