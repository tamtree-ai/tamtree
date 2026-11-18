import tseslint from 'typescript-eslint';

// authz A7: the studio decides from the permission list the server sent
// (`useCan`), never by comparing a role to a role name. A comparison that only
// *describes* a role (another member's badge) disables this on its line with a
// reason.
const ROLE_NAME = '/^(viewer|editor|admin|owner)$/';
// `x.role`, `x?.role` (a ChainExpression), and a bare `role`.
const ROLE_PATHS = ['property.name', 'expression.property.name', 'name'];
const NO_ROLE_COMPARISON = ROLE_PATHS.map((path) => ({
  selector:
    `BinaryExpression[operator=/^[!=]==?$/]:matches(` +
    `[left.${path}='role'][right.value=${ROLE_NAME}], ` +
    `[right.${path}='role'][left.value=${ROLE_NAME}])`,
  message: "Decide from permissions with useCan('<permission>'), not by comparing role names.",
}));

/* Every date and time on screen goes through `src/lib/format.ts`, which
   applies the timezone and clock the signed-in user chose on their account
   (user-profile). Formatting a date anywhere else ignores that choice without
   any visible error, so it is banned here rather than left to review.
   `n.toLocaleString()` on a number is fine and is not matched. */
const DATE_FORMATTING_MESSAGE =
  'Format dates with the helpers in src/lib/format.ts (formatDate, formatTime, formatDateTime, formatTimestamp, formatWith…): they apply the timezone and clock from the user’s account.';

export default tseslint.config(
  { ignores: ['dist', 'src/lib/studio-api.gen.ts'] },
  ...tseslint.configs.recommended,
  {
    files: ['src/**/*.{ts,tsx}'],
    ignores: ['src/lib/format.ts', 'src/**/*.test.{ts,tsx}', 'src/test/**'],
    rules: {
      'no-restricted-syntax': [
        'error',
        ...NO_ROLE_COMPARISON,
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
  {
    rules: {
      // The editor is extended through `src/ext` and never the other way round:
      // nothing here may import from an extension's folder or packages.
      'no-restricted-imports': [
        'error',
        {
          patterns: [
            {
              group: ['**/ee/**', '@tamtree/ee-*'],
              message: 'The editor never imports an extension. Extensions register through src/ext.',
            },
          ],
        },
      ],
    },
  },
);
