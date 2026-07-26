import '@testing-library/jest-dom/vitest';

import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

// vitest globals are off, so testing-library's automatic cleanup never
// registers itself — unmount between tests here instead.
afterEach(cleanup);

// jsdom implements no layout, so `scrollIntoView` is simply absent. Components
// that scroll a section into view (the agent config drawer) would throw on
// mount without this no-op; tests that care spy on it.
if (!Element.prototype.scrollIntoView) Element.prototype.scrollIntoView = () => {};

// jsdom has no IntersectionObserver at all (no layout, so "is this on
// screen" is meaningless to it). C2's lazy sections (`useInView`) need one to
// even mount, so default every test to "already in view" — same spirit as
// the scrollIntoView shim above: jsdom has no real viewport, so pretend
// everything is already positioned in it. A test that specifically wants to
// exercise the not-yet-in-view state stubs its own controllable mock instead
// (see ActivityFeed.test.tsx's "C2" describe block).
if (!('IntersectionObserver' in globalThis)) {
  class ImmediateIntersectionObserver implements IntersectionObserver {
    readonly root = null;
    readonly rootMargin = '';
    readonly scrollMargin = '';
    readonly thresholds: ReadonlyArray<number> = [];
    constructor(private readonly callback: IntersectionObserverCallback) {}
    observe(target: Element) {
      this.callback(
        [{ isIntersecting: true, target } as IntersectionObserverEntry],
        this,
      );
    }
    unobserve() {}
    disconnect() {}
    takeRecords(): IntersectionObserverEntry[] {
      return [];
    }
  }
  globalThis.IntersectionObserver = ImmediateIntersectionObserver as unknown as typeof IntersectionObserver;
}
