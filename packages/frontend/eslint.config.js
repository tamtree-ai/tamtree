import tseslint from 'typescript-eslint';

/* Every date and time on screen goes through `src/lib/format.ts`, which
   applies the timezone and clock the signed-in user chose on their account
   (user-profile). Formatting a date anywhere else ignores that choice without
   any visible error, so it is banned here rather than left to review.
   `n.toLocaleString()` on a number is fine and is not matched. */
const DATE_FORMATTING_MESSAGE =
  'Format dates with the helpers in src/lib/format.ts (formatDate, formatTime, formatDateTime, formatTimestamp, formatWith…): they apply the timezone and clock from the user’s account.';

export default tseslint.config(
  { ignores: ['dist'] },
  ...tseslint.configs.recommended,
  {
    files: ['src/**/*.{ts,tsx}'],
    ignores: ['src/lib/format.ts', 'src/**/*.test.{ts,tsx}'],
    rules: {
      'no-restricted-syntax': [
        'error',
        {
          selector: 'CallExpression[callee.property.name=/^toLocale(Date|Time)String$/]',
          message: DATE_FORMATTING_MESSAGE,
        },
        {
          selector:
            "CallExpression[callee.property.name='toLocaleString'][callee.object.type='NewExpression'][callee.object.callee.name='Date']",
          message: DATE_FORMATTING_MESSAGE,
        },
        {
          selector: "NewExpression[callee.object.name='Intl'][callee.property.name='DateTimeFormat']",
          message: DATE_FORMATTING_MESSAGE,
        },
        {
          selector: "CallExpression[callee.object.name='Intl'][callee.property.name='DateTimeFormat']",
          message: DATE_FORMATTING_MESSAGE,
        },
      ],
    },
  },
);
