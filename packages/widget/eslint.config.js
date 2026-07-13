import tseslint from 'typescript-eslint';

export default tseslint.config(
  { ignores: ['dist', 'scripts'] },
  ...tseslint.configs.recommended,
);
