import '@testing-library/jest-dom/vitest';

import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

// vitest globals are off, so testing-library's automatic cleanup never
// registers itself — unmount between tests here instead.
afterEach(cleanup);
