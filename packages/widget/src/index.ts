import { h, render } from 'preact';

export const WIDGET_VERSION = '0.1.0-dev.0';

export function mount(el: HTMLElement): void {
  render(h('div', null, `Tamtree widget ${WIDGET_VERSION}`), el);
}
