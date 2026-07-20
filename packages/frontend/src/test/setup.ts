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
