// Runs every check, even after one fails, and fails if any does. With --quick, without the end-to-end tests.
import {spawn, spawnSync} from 'node:child_process';
import {availableParallelism} from 'node:os';

const SECRETS = 'gitleaks --no-banner --redact --verbose';
// Vitest would use every processor, and some tests would run out of time.
const CLIENT_WORKERS = Math.max(1, Math.min(4, Math.floor(availableParallelism() / 2)));
const CHECKS = {
  Prettier: 'npm --prefix frontend run format:check',
  ESLint: 'npm --prefix frontend run lint',
  'ruff format': 'uv run ruff format --check .',
  'ruff check': 'uv run ruff check .',
  tsc: 'npm --prefix frontend run typecheck',
  ty: 'uv run ty check',
  'gitleaks, history': `${SECRETS} git .`,
  'gitleaks, folder': `${SECRETS} dir . --config ops/gitleaks-folder.toml`,
  'Backend tests': 'npm run test:backend',
};
// After the others: with four processors, beside them its slowest tests run out of time.
const CLIENT = {'Frontend tests': `npm run test:frontend -- -- --maxWorkers=${CLIENT_WORKERS}`};
const END_TO_END = {'End-to-end tests': 'make test-ui'};

function run([name, command]) {
  const start = Date.now();
  return new Promise(resolve => {
    const child = spawn(command, {shell: true, stdio: ['ignore', 'pipe', 'pipe']});
    let output = '';
    child.stdout.on('data', data => (output += data));
    child.stderr.on('data', data => (output += data));
    child.on('close', code => {
      const seconds = ((Date.now() - start) / 1000).toFixed(1);
      console.log(`\n=== ${name}: ${command}\n${output.trim()}`);
      resolve({name, passed: code === 0, seconds});
    });
  });
}

const packages = spawnSync('make', ['--silent', 'frontend/node_modules/.package-lock.json'], {stdio: 'inherit'});
if (packages.status !== 0) process.exit(1);

const results = await Promise.all(Object.entries(CHECKS).map(run));
results.push(...(await Promise.all(Object.entries(CLIENT).map(run))));
// On their own, because they wait for a browser and the other checks would slow it down.
if (!process.argv.includes('--quick')) results.push(...(await Promise.all(Object.entries(END_TO_END).map(run))));

console.log('\n=== Summary');
for (const {name, passed, seconds} of results) console.log(`${passed ? 'passed' : 'FAILED'}  ${name} (${seconds} s)`);
process.exitCode = results.every(({passed}) => passed) ? 0 : 1;
