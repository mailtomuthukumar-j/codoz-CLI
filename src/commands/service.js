import inquirer from 'inquirer';
import chalk from 'chalk';
import { readFileSync, existsSync, readdirSync, writeFileSync, mkdirSync } from 'fs';
import { join, resolve, dirname } from 'path';
import { spawn, execSync } from 'child_process';
import { v4 as uuidv4 } from 'uuid';
import os from 'os';

const HEADER = `
  CODOZ CLI v1.0
  ─────────────────`;

function log(msg, icon = '›') {
  console.log(`  ${icon} ${msg}`);
}

function logSuccess(msg) {
  console.log(chalk.green(`  ✔ ${msg}`));
}

function logError(msg) {
  console.log(chalk.red(`  ✖ ${msg}`));
}

function logInfo(msg) {
  console.log(chalk.cyan(`  ℹ ${msg}`));
}

function sanitizeDomain(domain) {
  return domain.toLowerCase().replace(/[^a-z0-9-_]/g, '-').substring(0, 50);
}

function getAutoConfig() {
  const cpuCores = os.cpus().length;
  return {
    includeSources: true,
    vectorStore: false,
    parallel: cpuCores > 2,
    maxParallelJobs: Math.max(1, cpuCores - 1)
  };
}

function getPythonCommand() {
  return process.platform === 'win32' ? 'py' : 'python3';
}

function getDatasetDir() {
  return join(process.cwd(), 'dataset');
}

function getInternalConfigPath() {
  return join(process.cwd(), '.codoz-config.json');
}

function getUserDataDir() {
  const home = process.env.HOME || process.env.USERPROFILE || '.';
  const appData = process.env.APPDATA || '';
  return join(process.platform === 'win32' && appData ? appData : home, '.codoz-agent');
}

function runPython(scriptPath, args, cwd) {
  return new Promise((resolve, reject) => {
    const pythonCmd = getPythonCommand();
    const child = spawn(pythonCmd, [scriptPath, ...args], { cwd });

    let stdout = '';
    let stderr = '';

    child.stdout.on('data', (data) => {
      stdout += data.toString();
    });

    child.stderr.on('data', (data) => {
      stderr += data.toString();
    });

    child.on('close', (code) => {
      resolve({ code, stdout, stderr });
    });

    child.on('error', reject);
  });
}

function runPythonSync(scriptPath, args, cwd) {
  const pythonCmd = getPythonCommand();
  try {
    const result = execSync(
      `"${pythonCmd}" "${scriptPath}" ${args.join(' ')}`,
      { encoding: 'utf-8', cwd, timeout: 30000 }
    );
    return { code: 0, stdout: result, stderr: '' };
  } catch (error) {
    return {
      code: error.status || 1,
      stdout: error.stdout?.toString() || '',
      stderr: error.stderr?.toString() || error.message
    };
  }
}

async function installCommand(rootDir) {
  console.log(chalk.cyan(HEADER));
  console.log('');

  const answers = await inquirer.prompt([
    {
      type: 'input',
      name: 'domains',
      message: '  Enter domain(s) — comma-separated:',
      default: 'python, javascript',
      validate: (input) => input && input.trim().length > 0 || 'Required'
    },
    {
      type: 'number',
      name: 'size',
      message: '  Dataset size per domain:',
      default: 500,
      validate: (input) => (input >= 10 && input <= 10000) || 'Must be 10-10000'
    },
    {
      type: 'list',
      name: 'formatChoice',
      message: '  Select output format:\n    1) JSON  - Full nested structure for ML models\n    2) JSONL - One record per line for streaming\n    3) CSV   - Tabular format for analysis tools\n    4) ALL   - Generate all formats',
      choices: ['1', '2', '3', '4'],
      filter: (input) => {
        const map = { '1': ['json'], '2': ['jsonl'], '3': ['csv'], '4': ['json', 'jsonl', 'csv'] };
        return map[input] || ['json'];
      }
    }
  ]);

  const domains = answers.domains
    .split(',')
    .map(d => sanitizeDomain(d.trim()))
    .filter(d => d.length > 0);

  if (domains.length === 0) {
    logError('No valid domains provided');
    process.exit(1);
  }

  const selectedFormats = answers.formatChoice;
  
  if (!selectedFormats || selectedFormats.length === 0) {
    logError('Invalid selection');
    process.exit(1);
  }

  const autoConfig = getAutoConfig();

  const config = {
    domains,
    size: answers.size,
    formats: selectedFormats,
    ...autoConfig,
    jobId: uuidv4(),
    createdAt: new Date().toISOString(),
    outputDir: process.cwd()
  };

  const configPath = getInternalConfigPath();
  writeFileSync(configPath, JSON.stringify(config, null, 2));

  const datasetDir = getDatasetDir();
  if (!existsSync(datasetDir)) {
    mkdirSync(datasetDir, { recursive: true });
    logSuccess('Created dataset folder');
  }

  console.log('');
  logSuccess('Configuration saved');

  const orchestratorPath = resolve(rootDir, 'core', 'orchestrator.py');

  if (!existsSync(orchestratorPath)) {
    logError(`Backend not found: ${orchestratorPath}`);
    process.exit(1);
  }

  console.log('');
  log('Starting pipeline...', '🚀');

  try {
    const result = await runPython(
      orchestratorPath,
      ['--config', configPath],
      process.cwd()
    );

    if (result.code === 0) {
      console.log('');
      logSuccess('Dataset generated successfully');
      console.log('');
      
      const outputFormats = config.formats;
      console.log('  Location: ' + chalk.green(process.cwd() + '/dataset/'));
      
      const existingFiles = [];
      const fs = require('fs');
      const datasetDir = join(process.cwd(), 'dataset');
      
      if (fs.existsSync(datasetDir)) {
        const files = fs.readdirSync(datasetDir);
        for (const file of files) {
          const ext = file.split('.').pop();
          if (outputFormats.includes(ext)) {
            existingFiles.push(file);
            console.log(chalk.gray(`    • dataset/${file}`));
          }
        }
      }
      
      if (existingFiles.length === 0) {
        for (const domain of domains) {
          for (const fmt of outputFormats) {
            console.log(chalk.gray(`    • dataset/${domain}.${fmt}`));
          }
        }
      }
      
      console.log('');
      logInfo(`Selected formats: ${outputFormats.map(f => f.toUpperCase()).join(', ')}`);
      console.log(`Records: ${result.stdout.match(/Records: (\d+)/)?.[1] || 'N/A'}`);
      console.log('');
    } else {
      console.log('');
      logError('Generation failed');
      if (result.stderr) {
        const errorLine = result.stderr.split('\n').find(l => l.includes('Error')) || result.stderr.substring(0, 100);
        console.log(chalk.gray(`    ${errorLine}`));
      }
      console.log('');
      process.exit(1);
    }
  } catch (error) {
    console.log('');
    logError(`Error: ${error.message}`);
    console.log('');
    process.exit(1);
  }
}

async function listCommand(rootDir) {
  console.log(chalk.cyan(HEADER));
  console.log('');

  const datasetDir = getDatasetDir();

  if (!existsSync(datasetDir)) {
    logInfo('No datasets found. Run: codoz service install');
    console.log('');
    return;
  }

  const files = readdirSync(datasetDir)
    .filter(f => f.endsWith('.json'))
    .map(f => {
      const path = join(datasetDir, f);
      const content = readFileSync(path, 'utf-8');
      try {
        const data = JSON.parse(content);
        return {
          name: f,
          count: Array.isArray(data) ? data.length : 0,
          domain: f.replace('.json', '')
        };
      } catch {
        return { name: f, count: 0, domain: f.replace('.json', '') };
      }
    });

  if (files.length === 0) {
    logInfo('No datasets found');
    console.log('');
    return;
  }

  console.log('  ' + '─'.repeat(40));
  console.log(`  ${chalk.bold('Dataset').padEnd(25)}${chalk.bold('Records')}`);
  console.log('  ' + '─'.repeat(40));

  for (const file of files) {
    console.log(
      `  ${chalk.cyan(file.domain.padEnd(25))}${file.count}`
    );
  }

  console.log('  ' + '─'.repeat(40));
  console.log(`  ${files.length} dataset(s)\n`);
}

export { installCommand, listCommand };
