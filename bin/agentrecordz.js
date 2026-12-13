#!/usr/bin/env node
/*
 * npx launcher for AgentRecordz.
 *
 * The first run creates a private Python environment in ~/.agentrecordz/venv,
 * installs AgentRecordz into it and downloads the Chromium browser. After that,
 * every argument is passed straight to the `agentrecordz` command:
 *
 *   npx agentrecordz setup claude-code
 *   npx agentrecordz view
 *
 * Environment: AGENTRECORDZ_HOME (default ~/.agentrecordz), AGENTRECORDZ_PYTHON
 * (a specific Python 3.10+ to use).
 */
'use strict';

const { spawnSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const isWindows = process.platform === 'win32';
const root = path.join(__dirname, '..');
const sdk = path.join(root, 'packages', 'sdk-python');
const version = require('../package.json').version;

const home = process.env.AGENTRECORDZ_HOME || path.join(os.homedir(), '.agentrecordz');
const venv = path.join(home, 'venv');
const python = path.join(venv, isWindows ? 'Scripts' : 'bin', isWindows ? 'python.exe' : 'python');
const marker = path.join(venv, `.agentrecordz-${version}`);

function fail(message) {
  console.error(`\nagentrecordz: ${message}`);
  process.exit(1);
}

function run(command, args, options) {
  return spawnSync(command, args, Object.assign({ stdio: 'inherit' }, options));
}

/** Returns [major, minor] if this command is a working Python, otherwise null. */
function probe(command, prefix) {
  const result = spawnSync(
    command,
    prefix.concat(['-c', 'import sys; print(sys.version_info[0], sys.version_info[1])']),
    { encoding: 'utf8' }
  );
  if (result.error || result.status !== 0) return null;
  const match = /(\d+) (\d+)/.exec(result.stdout);
  return match ? [Number(match[1]), Number(match[2])] : null;
}

function findPython() {
  const candidates = [];
  if (process.env.AGENTRECORDZ_PYTHON) candidates.push([process.env.AGENTRECORDZ_PYTHON, []]);
  if (isWindows) candidates.push(['py', ['-3']]);
  candidates.push(['python3', []], ['python', []]);
  for (const [command, prefix] of candidates) {
    const found = probe(command, prefix);
    if (found && (found[0] > 3 || (found[0] === 3 && found[1] >= 10))) return [command, prefix];
  }
  return null;
}

function ensureInstalled() {
  if (fs.existsSync(marker) && fs.existsSync(python)) return;

  if (!fs.existsSync(path.join(sdk, 'pyproject.toml'))) {
    fail('the Python package is missing from this download. Reinstall AgentRecordz.');
  }
  const found = findPython();
  if (!found) {
    fail('Python 3.10 or newer is required. Install it from https://www.python.org/downloads/ ' +
      'or set AGENTRECORDZ_PYTHON to its path.');
  }

  console.error('AgentRecordz: first-time setup (a few minutes, once only)...');
  fs.mkdirSync(home, { recursive: true });
  if (!fs.existsSync(python)) {
    const made = run(found[0], found[1].concat(['-m', 'venv', venv]));
    if (made.status !== 0) fail('could not create the Python environment.');
  }
  const installed = run(python, ['-m', 'pip', 'install', '--quiet', `${sdk}[mcp]`]);
  if (installed.status !== 0) fail('could not install the Python package (see the message above).');
  console.error('AgentRecordz: downloading the Chromium browser...');
  const browser = run(python, ['-m', 'playwright', 'install', 'chromium']);
  if (browser.status !== 0) fail('could not download Chromium (see the message above).');

  for (const name of fs.readdirSync(venv)) {
    if (name.startsWith('.agentrecordz-')) fs.unlinkSync(path.join(venv, name));
  }
  fs.writeFileSync(marker, new Date().toISOString());
  console.error('AgentRecordz: ready.\n');
}

ensureInstalled();
const result = run(python, ['-m', 'agentrecordz'].concat(process.argv.slice(2)), {
  env: Object.assign({}, process.env, { PYTHONIOENCODING: 'utf-8' }),
});
process.exit(result.status === null ? 1 : result.status);
