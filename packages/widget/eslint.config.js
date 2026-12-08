import tseslint from 'typescript-eslint';

export default tseslint.config(
  { ignores: ['dist', 'scripts'] },
  ...tseslint.configs.recommended,
  {
    rules: {
      // The widget ships as one public bundle: it imports no extension code.
      'no-restricted-imports': [
        'error',
        {
          patterns: [
            {
              group: ['**/ee/**', '@tamtree/ee-*'],
              message: 'The widget is one public bundle and never imports an extension.',
            },
          ],
        },
      ],
    },
  },
);
