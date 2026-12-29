import js from '@eslint/js';
import {defineConfig, globalIgnores} from 'eslint/config';
import jsxA11y from 'eslint-plugin-jsx-a11y';
import reactHooks from 'eslint-plugin-react-hooks';
import tseslint from 'typescript-eslint';

const NAMES = '^\\s*(StockAnalyst|Copilot|SMA|RSI|ADX|EMA|Bollinger)'; // the same in every language
const WORD = '[A-Za-z]{2}';
const SHOWN = 'JSXAttribute[name.name=/^(label|title|placeholder|alt|help|waiting|value|delta|aria-label)$/]';
const message = 'Texts go in src/texts, in every language.';

export default defineConfig(
  globalIgnores(['dist', 'coverage']),
  js.configs.recommended,
  tseslint.configs.recommended,
  reactHooks.configs.flat.recommended,
  jsxA11y.flatConfigs.recommended,
  {
    linterOptions: {reportUnusedDisableDirectives: 'error'},
    rules: {complexity: ['error', 15]},
  },
  {
    files: ['src/**/*.tsx'],
    ignores: ['src/**/*.test.tsx', 'src/testing/**'],
    rules: {
      'no-restricted-syntax': [
        'error',
        {selector: `JSXText[value=/${WORD}/]:not([value=/${NAMES}/])`, message},
        {selector: `${SHOWN} > Literal[value=/${WORD}/]:not([value=/${NAMES}/])`, message},
        {selector: `${SHOWN} TemplateElement[value.raw=/${WORD}/]`, message},
        {selector: `${SHOWN} ConditionalExpression > Literal[value=/${WORD}/]`, message},
        {selector: `JSXElement > JSXExpressionContainer > Literal[value=/${WORD}/]`, message},
        {
          selector: `JSXElement > JSXExpressionContainer > TemplateLiteral > TemplateElement[value.raw=/${WORD}/]`,
          message,
        },
      ],
    },
  },
);
