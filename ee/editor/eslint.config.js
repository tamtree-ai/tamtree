// Tamtree Enterprise Edition. Copyright (c) 2026 Tamtree Contributors. All rights reserved.
// Proprietary: see the LICENSE file at the root of this edition. Not covered by the core licence.
import tseslint from 'typescript-eslint';

export default tseslint.config({ ignores: ['dist'] }, ...tseslint.configs.recommended, {
  rules: {
    // The edition reaches the editor through its declared surface only:
    // `@tamtree/frontend/ext` and the generated API client.
    'no-restricted-imports': [
      'error',
      {
        patterns: [
          {
            group: ['@tamtree/frontend', '@tamtree/frontend/*', '!@tamtree/frontend/ext'],
            message: 'Import the editor through @tamtree/frontend/ext only.',
          },
          {
            group: ['**/packages/**', '@tamtree/widget', '@tamtree/widget/*'],
            message: 'The edition never reaches into the core by path.',
          },
        ],
      },
    ],
  },
});
