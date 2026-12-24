// Stop hook: runs the quick checks and sends what fails back to Claude, once per turn.
import {spawnSync} from 'node:child_process';
import {readFileSync} from 'node:fs';

const BLOCK = 2;

function failedSections(output) {
  const sections = output.split(/^=== /m);
  const failed = [...output.matchAll(/^FAILED {2}(.+) \([\d.]+ s\)$/gm)].map(([, name]) => name);
  const kept = sections.filter(section => failed.some(name => section.startsWith(`${name}: `)));
  return kept.length > 0 ? kept.join('\n') : output;
}

const {stop_hook_active: alreadyBlocked} = JSON.parse(readFileSync(0, 'utf8'));
if (alreadyBlocked) process.exit(0);

const check = spawnSync('npm', ['run', 'check:quick'], {
  cwd: process.env.CLAUDE_PROJECT_DIR,
  encoding: 'utf8',
  maxBuffer: Infinity,
});
if (check.status !== 0) {
  const output = check.error?.message ?? failedSections(check.stdout + check.stderr);
  console.error(`npm run check:quick failed. Fix this before finishing:\n\n${output}`);
  process.exitCode = BLOCK;
}
