// PreToolUse hook: blocks edits to .env, by the editing tools or by the usual shell commands.
// It can't recognise every command: a script that opens the file itself gets through.
import {readFileSync} from 'node:fs';
import {basename} from 'node:path';

const BLOCK = 2;
const ENV_FILE = String.raw`(?:[^\s;|&<>]*/)?["']?\.env(?![\w.-])`;
const REDIRECTION = new RegExp(String.raw`>[|&]?\s*["']?${ENV_FILE}`);
const WRITING_COMMAND = new RegExp(
  String.raw`\b(?:tee|cp|mv|rm|ln|dd|install|touch|truncate|shred|unlink|(?:sed|perl)\s[^;|&\n]*-\w*i)\b[^;|&\n]*[\s"'=/]${ENV_FILE}`,
);

function editsEnv({file_path: file, notebook_path: notebook, command = ''}) {
  return basename(file ?? notebook ?? '') === '.env' || REDIRECTION.test(command) || WRITING_COMMAND.test(command);
}

const {tool_input: input} = JSON.parse(readFileSync(0, 'utf8'));
if (editsEnv(input)) {
  console.error('.env is protected: ask the user to change it themselves.');
  process.exitCode = BLOCK;
}
