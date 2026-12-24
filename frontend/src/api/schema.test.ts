import {readFile} from 'node:fs/promises';
import openapiTS, {astToString} from 'openapi-typescript';
import {format, resolveConfig} from 'prettier';
import {expect, test} from 'vitest';

test('the types are those of the description of the API; if not, run: make api-types', async () => {
  const description = JSON.parse(await readFile('openapi.json', 'utf8'));
  const written = await readFile('src/api/schema.d.ts', 'utf8');
  const generated = await format(astToString(await openapiTS(description)), {
    ...(await resolveConfig('src/api/schema.d.ts')),
    parser: 'typescript',
  });
  expect(written).toContain(generated);
});
