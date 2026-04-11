#!/usr/bin/env node

import { fileURLToPath } from 'url';
import { dirname } from 'path';
import { spawn } from 'child_process';
import { existsSync } from 'fs';
import { join } from 'path';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

function getPythonCommand() {
  const commands = ['py', 'python3', 'python'];
  for (const cmd of commands) {
    try {
      const { execSync } = require('child_process');
      execSync(`${cmd} --version`, { stdio: 'ignore' });
      return cmd;
    } catch (e) {
      continue;
    }
  }
  return 'py';
}

function getRootDir() {
  const possibleRoots = [
    __dirname,
    join(__dirname, '..'),
    join(__dirname, '..', '..'),
    process.cwd()
  ];
  
  for (const root of possibleRoots) {
    const orchestratorPath = join(root, 'core', 'orchestrator.py');
    if (existsSync(orchestratorPath)) {
      return root;
    }
  }
  
  return __dirname;
}

if (require.main === module) {
  const arg = process.argv[2];
  
  if (arg === 'output_dir') {
    const { getUserDataDir } = require('./core/user_config.js');
    console.log(join(getUserDataDir(), 'output'));
  } else if (arg === 'root_dir') {
    console.log(getRootDir());
  } else {
    console.log(JSON.stringify({ error: 'Unknown command' }));
    process.exit(1);
  }
}

export { getPythonCommand, getRootDir };
