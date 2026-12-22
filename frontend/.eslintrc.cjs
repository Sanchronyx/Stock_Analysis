module.exports = {
  root: true,
  env: { browser: true, es2022: true },
  parser: '@typescript-eslint/parser',
  parserOptions: { sourceType: 'module' },
  plugins: ['@typescript-eslint', 'react-hooks'],
  extends: ['eslint:recommended'],
  rules: {
    'react-hooks/rules-of-hooks': 'error',
    'no-undef': 'off', // TypeScript checks names, including types and DOM globals.
    'no-unused-vars': 'off', // Checked by noUnusedLocals and noUnusedParameters.
  },
}
