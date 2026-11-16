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

export default tseslint.config(
  { ignores: ['dist'] },
  ...tseslint.configs.recommended,
  {
    files: ['src/**/*.{ts,tsx}'],
    ignores: ['src/**/*.test.{ts,tsx}', 'src/test/**'],
    rules: {
      'no-restricted-syntax': ['error', ...NO_ROLE_COMPARISON],
    },
  },
);
