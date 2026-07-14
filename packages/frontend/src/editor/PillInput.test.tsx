import { render } from '@testing-library/react';
import { createRef } from 'react';
import { describe, expect, it, vi } from 'vitest';

import { PillInput, type PillInputHandle } from './PillInput';

const REF = '{{ $node("n1").json["email_body"] }}';

function textbox(container: HTMLElement): HTMLElement {
  return container.querySelector('[role="textbox"]') as HTMLElement;
}

describe('PillInput rendering', () => {
  it('1. renders pills and text from a mixed value', () => {
    const { container } = render(
      <PillInput
        value={`Summarize ${REF} now`}
        onChange={() => {}}
        ariaLabel="Prompt"
        nodeNames={{ n1: 'Manual Trigger' }}
      />,
    );
    const box = textbox(container);
    const pill = box.querySelector('[data-kind="ref"]') as HTMLElement;
    expect(pill.textContent).toBe('Manual Trigger · email_body');
    expect(pill.getAttribute('data-raw')).toBe(REF);
    expect(box.textContent).toBe('Summarize Manual Trigger · email_body now');
  });

  it('1b. unknown nodeId renders a warning pill showing the raw id', () => {
    const { container } = render(
      <PillInput value={REF} onChange={() => {}} ariaLabel="Prompt" nodeNames={{}} />,
    );
    const pill = textbox(container).querySelector('[data-kind="ref"]') as HTMLElement;
    expect(pill.textContent).toBe('n1 · email_body');
    expect(pill.className).toContain('warning');
    expect(pill.title).toContain('Unknown step');
  });

  it('2. expr segments render as ƒx chips with the full raw in title', () => {
    const raw = '{{ $json["x"] + 1 }}';
    const { container } = render(
      <PillInput value={raw} onChange={() => {}} ariaLabel="Prompt" nodeNames={{}} />,
    );
    const chip = textbox(container).querySelector('[data-kind="expr"]') as HTMLElement;
    expect(chip.textContent).toBe('ƒx $json["x"] + 1');
    expect(chip.title).toBe(raw);
  });

  it('never sets innerHTML — a field name with markup renders as text', () => {
    const raw = '{{ $node("n1").json["<img src=x onerror=alert(1)>"] }}';
    const { container } = render(
      <PillInput value={raw} onChange={() => {}} ariaLabel="Prompt" nodeNames={{ n1: 'Step' }} />,
    );
    const box = textbox(container);
    expect(box.querySelector('img')).toBeNull();
    expect(box.textContent).toContain('<img src=x onerror=alert(1)>');
  });
});

describe('PillInput controlled sync', () => {
  it('3. external value change rebuilds; identical value does not', () => {
    const { container, rerender } = render(
      <PillInput value="alpha" onChange={() => {}} ariaLabel="Prompt" nodeNames={{}} />,
    );
    const box = textbox(container);
    const firstNode = box.firstChild;
    // identical value → same DOM nodes, no rebuild
    rerender(<PillInput value="alpha" onChange={() => {}} ariaLabel="Prompt" nodeNames={{}} />);
    expect(box.firstChild).toBe(firstNode);
    // different value → rebuilt
    rerender(<PillInput value="beta" onChange={() => {}} ariaLabel="Prompt" nodeNames={{}} />);
    expect(box.firstChild).not.toBe(firstNode);
    expect(box.textContent).toBe('beta');
  });

  it('7. a step rename updates the label without firing onChange', () => {
    const onChange = vi.fn();
    const { container, rerender } = render(
      <PillInput value={REF} onChange={onChange} ariaLabel="Prompt" nodeNames={{ n1: 'Old Name' }} />,
    );
    const box = textbox(container);
    expect(box.querySelector('[data-kind="ref"]')?.textContent).toBe('Old Name · email_body');
    rerender(
      <PillInput value={REF} onChange={onChange} ariaLabel="Prompt" nodeNames={{ n1: 'New Name' }} />,
    );
    const pill = box.querySelector('[data-kind="ref"]') as HTMLElement;
    expect(pill.textContent).toBe('New Name · email_body');
    expect(pill.getAttribute('data-raw')).toBe(REF); // raw untouched
    expect(onChange).not.toHaveBeenCalled();
  });
});

describe('PillInput imperative + input constraints', () => {
  it('4. insertRef appends the canonical raw and fires onChange character-exact', () => {
    const onChange = vi.fn();
    const ref = createRef<PillInputHandle>();
    render(
      <PillInput ref={ref} value="Hi " onChange={onChange} ariaLabel="Prompt" nodeNames={{ n1: 'Manual Trigger' }} />,
    );
    ref.current!.insertRef('n1', 'email_body');
    expect(onChange).toHaveBeenCalledTimes(1);
    // no automatic surrounding spaces (invariant I3)
    expect(onChange).toHaveBeenCalledWith('Hi {{ $node("n1").json["email_body"] }}');
  });

  it('5. paste strips to plain text (preventDefault + reads text/plain)', () => {
    const { container } = render(
      <PillInput value="" onChange={() => {}} ariaLabel="Prompt" nodeNames={{}} />,
    );
    const box = textbox(container);
    const getData = vi.fn().mockReturnValue('pasted');
    const event = new Event('paste', { bubbles: true, cancelable: true });
    Object.defineProperty(event, 'clipboardData', { value: { getData } });
    box.dispatchEvent(event);
    expect(event.defaultPrevented).toBe(true);
    expect(getData).toHaveBeenCalledWith('text/plain');
  });

  it('6. beforeinput formatBold is prevented; insertText is allowed', () => {
    const { container } = render(
      <PillInput value="" onChange={() => {}} ariaLabel="Prompt" nodeNames={{}} />,
    );
    const box = textbox(container);
    const bold = new InputEvent('beforeinput', { bubbles: true, cancelable: true, inputType: 'formatBold' });
    box.dispatchEvent(bold);
    expect(bold.defaultPrevented).toBe(true);

    const type = new InputEvent('beforeinput', { bubbles: true, cancelable: true, inputType: 'insertText' });
    box.dispatchEvent(type);
    expect(type.defaultPrevented).toBe(false);
  });

  it('6b. single-line blocks Enter/paragraph; multiline allows it', () => {
    const single = render(
      <PillInput value="" onChange={() => {}} ariaLabel="Prompt" nodeNames={{}} />,
    );
    const singleBox = textbox(single.container);
    const p1 = new InputEvent('beforeinput', { bubbles: true, cancelable: true, inputType: 'insertParagraph' });
    singleBox.dispatchEvent(p1);
    expect(p1.defaultPrevented).toBe(true);

    const multi = render(
      <PillInput value="" onChange={() => {}} ariaLabel="Prompt" nodeNames={{}} multiline />,
    );
    const multiBox = textbox(multi.container);
    const p2 = new InputEvent('beforeinput', { bubbles: true, cancelable: true, inputType: 'insertParagraph' });
    multiBox.dispatchEvent(p2);
    expect(p2.defaultPrevented).toBe(false);
  });
});
