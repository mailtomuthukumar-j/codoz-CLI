import inquirer from 'inquirer';
import chalk from 'chalk';
import ora from 'ora';
import { readFileSync, existsSync, readdirSync, writeFileSync } from 'fs';
import { join, resolve } from 'path';
import { spawn, execSync } from 'child_process';
import { v4 as uuidv4 } from 'uuid';

const LOGO = `
    ╔═══════════════════════════════════════╗
    ║                                       ║
    ║   ██████╗ ██████╗ ███████╗███╗   ███╗║
    ║   ██╔══██╗██╔══██╗██╔════╝████╗ ████║
    ║   ██████╔╝██████╔╝███████╗██╔████╔██║
    ║   ██╔══██╗██╔══██╗╚════██║██║╚██╔╝██║
    ║   ██████╔╝██████╔╝███████║██║ ╚═╝ ██║
    ║   ╚═════╝ ╚═════╝ ╚══════╝╚═╝     ╚═╝
    ║                                       ║
    ║   AI Dataset Generation CLI           ║
    ║                                       ║
    ╚═══════════════════════════════════════╝
`;

const STAGES = [
  { name: 'Discovering sources', icon: '🔍' },
  { name: 'Scraping content', icon: '🌐' },
  { name: 'Cleaning data', icon: '✨' },
  { name: 'Classifying records', icon: '🏷️' },
  { name: 'Validating quality', icon: '✓' },
  { name: 'Packaging output', icon: '📦' }
];

function getPythonCommand() {
  return process.platform === 'win32' ? 'py' : 'python3';
}

function resolvePath(rootDir, ...paths) {
  return resolve(join(rootDir, ...paths));
}

function runPythonScript(scriptPath, scriptArgs, cwd, logFn) {
  return new Promise((resolve, reject) => {
    const pythonCmd = getPythonCommand();
    const args = [scriptPath, ...scriptArgs];

    logFn('debug', `Python: ${pythonCmd}`);
    logFn('debug', `Script: ${scriptPath}`);
    logFn('debug', `Args: ${args.join(' ')}`);

    const child = spawn(pythonCmd, args, { cwd, env: { ...process.env } });

    let stdout = '';
    let stderr = '';

    child.stdout.on('data', (data) => {
      const text = data.toString();
      stdout += text;
      logFn('debug', text);
    });

    child.stderr.on('data', (data) => {
      const text = data.toString();
      stderr += text;
      logFn('debug', `[ERR] ${text}`);
    });

    child.on('close', (code) => {
      logFn('debug', `Exit: ${code}`);
      resolve({ code, stdout, stderr });
    });

    child.on('error', (err) => {
      reject(err);
    });
  });
}

function runPythonSync(scriptPath, scriptArgs, cwd, logFn) {
  const pythonCmd = getPythonCommand();

  if (!existsSync(scriptPath)) {
    throw new Error(`Script not found: ${scriptPath}`);
  }

  logFn('debug', `Sync: ${pythonCmd} "${scriptPath}" ${scriptArgs.join(' ')}`);

  try {
    const result = execSync(
      [pythonCmd, `"${scriptPath}"`, ...scriptArgs].join(' '),
      { encoding: 'utf-8', cwd, stdio: ['pipe', 'pipe', 'pipe'], timeout: 30000 }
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

function getUserDataDir() {
  const home = process.env.HOME || process.env.USERPROFILE || '.';
  const appData = process.env.APPDATA || '';
  return join(process.platform === 'win32' && appData ? appData : home, '.codoz-agent');
}

function getOutputDir(rootDir) {
  return join(getUserDataDir(), 'output');
}

function printLogo() {
  console.log(chalk.cyan(LOGO));
}

function printSuccess(domain, size, outputDir, logFn) {
  console.log(chalk.green(`
    ╔═══════════════════════════════════════════════════════╗
    ║                                                       ║
    ║   ✓ Successfully generated ${String(size).padEnd(5)} records     ║
    ║                                                       ║
    ║   Domain: ${domain.padEnd(43)}║
    ║                                                       ║
    ║   📦 Output: ${outputDir.split(/[/\\]/).slice(-2).join('/').padEnd(41)}║
    ║                                                       ║
    ║   Run:   codoz service list                           ║
    ║                                                       ║
    ╚═══════════════════════════════════════════════════════╝
  `));
}

function printError(message, logFn) {
  console.log(chalk.red(`
    ╔═══════════════════════════════════════════════════════╗
    ║                                                       ║
    ║   ✖ Generation failed                                 ║
    ║                                                       ║
    ║   ${message.substring(0, 50).padEnd(51)}║
    ║                                                       ║
    ╚═══════════════════════════════════════════════════════╝
  `));
}

function printProgress(stageIndex, progress, logFn) {
  if (stageIndex < STAGES.length) {
    const stage = STAGES[stageIndex];
    const bar = '█'.repeat(Math.floor(progress / 5)) + '░'.repeat(20 - Math.floor(progress / 5));
    logFn('info', `\r    ${stage.icon} ${stage.name} [${bar}] ${progress}%`);
  }
}

async function installCommand(rootDir, logFn = console.log) {
  printLogo();
  
  logFn('debug', `Root: ${resolvePath(rootDir)}`);

  const answers = await inquirer.prompt([
    {
      type: 'input',
      name: 'domainsInput',
      message: '  📚 Enter domain(s) — comma-separated:',
      default: 'python, javascript',
      validate: (input) => input && input.trim().length > 0 || 'Required'
    },
    {
      type: 'list',
      name: 'format',
      message: '  📄 Select output format:',
      choices: [
        { name: 'JSON (Recommended for AI/ML)', value: 'JSON' },
        { name: 'CSV (Spreadsheet compatible)', value: 'CSV' },
        { name: 'TXT (Plain text)', value: 'TXT' },
        { name: 'ALL (JSON + CSV + TXT)', value: 'ALL' }
      ],
      default: 'JSON'
    },
    {
      type: 'number',
      name: 'size',
      message: '  📊 Dataset size per domain:',
      default: 500,
      validate: (input) => (input >= 10 && input <= 10000) || 'Must be 10-10000'
    },
    {
      type: 'confirm',
      name: 'vectorStore',
      message: '  💾 Ingest into ChromaDB vector store?',
      default: false
    },
    {
      type: 'confirm',
      name: 'parallel',
      message: '  ⚡ Enable parallel processing?',
      default: true
    }
  ]);

  const domains = answers.domainsInput
    .split(',')
    .map(d => d.trim().toLowerCase())
    .filter(d => d.length > 0);

  if (domains.length === 0) {
    printError('No valid domains provided');
    process.exit(1);
  }

  const config = {
    domains,
    format: answers.format,
    size: answers.size,
    includeSources: true,
    vectorStore: answers.vectorStore,
    parallel: answers.parallel,
    maxParallelJobs: answers.parallel ? 3 : 1,
    jobId: uuidv4(),
    createdAt: new Date().toISOString()
  };

  console.log(chalk.cyan('\n  Configuration saved'));
  logFn('debug', `Config: ${JSON.stringify(config, null, 2)}`);

  const configDir = process.cwd();
  const configPath = resolvePath(configDir, 'config.json');
  writeFileSync(configPath, JSON.stringify(config, null, 2));

  console.log(chalk.cyan('\n  🚀 Generating dataset...\n'));

  const orchestratorPath = resolvePath(rootDir, 'core', 'orchestrator.py');

  if (!existsSync(orchestratorPath)) {
    printError(`orchestrator.py not found at ${orchestratorPath}`);
    process.exit(1);
  }

  const spinner = ora({
    text: '  Initializing pipeline...',
    spinner: 'dots'
  }).start();

  try {
    const result = await runPythonScript(
      orchestratorPath,
      ['--config', configPath],
      configDir,
      logFn
    );

    spinner.stop();

    if (result.code === 0) {
      const outputDir = getOutputDir(rootDir);
      printSuccess(domains[0], answers.size, outputDir, logFn);
    } else {
      const errorMatch = result.stderr.match(/Error:?\s*(.+)/i);
      const errorMsg = errorMatch ? errorMatch[1] : 'Check logs for details';
      printError(errorMsg, logFn);
    }

    process.exit(result.code);

  } catch (error) {
    spinner.fail();
    printError(error.message, logFn);
    process.exit(1);
  }
}

async function listCommand(rootDir, logFn = console.log) {
  const outputDir = getOutputDir(rootDir);

  console.log(chalk.cyan('\n  📦 CODOZ Datasets\n'));

  if (!existsSync(outputDir)) {
    console.log(chalk.yellow('  No datasets generated yet.'));
    console.log(chalk.gray('  Run: codoz service install\n'));
    return;
  }

  const subdirs = readdirSync(outputDir).filter(item =>
    existsSync(join(outputDir, item, 'metadata.json'))
  );

  if (subdirs.length === 0) {
    console.log(chalk.yellow('  No datasets found.'));
    return;
  }

  console.log('  ' + '─'.repeat(70));
  console.log(
    '  ' +
    chalk.bold('Domain').padEnd(18) +
    chalk.bold('Records').padEnd(12) +
    chalk.bold('Quality').padEnd(12) +
    chalk.bold('Date')
  );
  console.log('  ' + '─'.repeat(70));

  for (const dir of subdirs) {
    try {
      const metadata = JSON.parse(
        readFileSync(join(outputDir, dir, 'metadata.json'), 'utf-8')
      );

      const domain = chalk.cyan(metadata.domain.padEnd(18));
      const records = String(metadata.total_records || 0).padEnd(12);
      const quality = metadata.overall_score
        ? `${metadata.overall_score}/100`.padEnd(12)
        : 'N/A'.padEnd(12);
      const date = metadata.generated_at
        ? new Date(metadata.generated_at).toLocaleDateString()
        : 'N/A';

      console.log(`  ${domain}${records}${chalk.green(quality)}${chalk.gray(date)}`);
    } catch (e) {
      continue;
    }
  }

  console.log('  ' + '─'.repeat(70));
  console.log(`  ${subdirs.length} dataset(s) found\n`);
}

async function statusCommand(jobId, rootDir, logFn = console.log) {
  console.log(chalk.cyan(`\n  Checking job status...\n`));

  const absoluteRootDir = resolvePath(rootDir);
  const jobQueuePath = resolvePath(absoluteRootDir, 'core', 'job_queue.py');

  if (!existsSync(jobQueuePath)) {
    console.log(chalk.red('  ✖ Job queue not available\n'));
    return;
  }

  try {
    const result = runPythonSync(
      jobQueuePath,
      ['status', jobId],
      absoluteRootDir,
      logFn
    );

    if (result.code !== 0 || !result.stdout.trim()) {
      console.log(chalk.yellow(`  ✖ Job '${jobId}' not found\n`));
      return;
    }

    const job = JSON.parse(result.stdout);

    const statusIcon = {
      'pending': '⏳',
      'running': '⚙️',
      'done': '✓',
      'failed': '✖'
    }[job.status] || '?';

    const statusColor = {
      'pending': chalk.gray,
      'running': chalk.yellow,
      'done': chalk.green,
      'failed': chalk.red
    }[job.status] || chalk.white;

    console.log('  ' + '─'.repeat(50));
    console.log(`  ${statusIcon} Status:    ${statusColor(job.status)}`);
    console.log(`    Domain:    ${chalk.cyan(job.domain)}`);
    console.log(`    Progress: ${chalk.green(job.progress + '%')}`);
    if (job.quality_score) {
      console.log(`    Quality:   ${chalk.green(job.quality_score + '/100')}`);
    }
    if (job.result_path) {
      console.log(`    Output:    ${chalk.gray(job.result_path)}`);
    }
    if (job.error_msg) {
      console.log(`    Error:     ${chalk.red(job.error_msg)}`);
    }
    console.log('  ' + '─'.repeat(50) + '\n');

  } catch (error) {
    console.log(chalk.red(`  ✖ Error checking status: ${error.message}\n`));
  }
}

async function replayCommand(jobId, rootDir, logFn = console.log) {
  printLogo();
  console.log(chalk.cyan(`\n  🔄 Replaying job\n`));

  const outputDir = getOutputDir(rootDir);

  if (!existsSync(outputDir)) {
    console.log(chalk.red('  ✖ No datasets found\n'));
    return;
  }

  const subdirs = readdirSync(outputDir).filter(item =>
    existsSync(join(outputDir, item, 'config.json'))
  );

  let foundConfig = null;

  for (const dir of subdirs) {
    try {
      const config = JSON.parse(
        readFileSync(join(outputDir, dir, 'config.json'), 'utf-8')
      );
      if (config.jobId === jobId || dir.includes(jobId)) {
        foundConfig = config;
        break;
      }
    } catch (e) {
      continue;
    }
  }

  if (!foundConfig) {
    console.log(chalk.red(`  ✖ Could not find job '${jobId}'\n`));
    return;
  }

  console.log(chalk.cyan(`  Found: ${foundConfig.domains.join(', ')}`));

  const { confirm } = await inquirer.prompt([
    {
      type: 'confirm',
      name: 'confirm',
      message: '  Continue with replay?',
      default: true
    }
  ]);

  if (!confirm) {
    console.log(chalk.yellow('  Cancelled\n'));
    return;
  }

  foundConfig.jobId = uuidv4();
  foundConfig.createdAt = new Date().toISOString();

  const configDir = process.cwd();
  const configPath = resolvePath(configDir, 'config.json');
  writeFileSync(configPath, JSON.stringify(foundConfig, null, 2));

  console.log(chalk.cyan('\n  🚀 Re-generating dataset...\n'));

  const orchestratorPath = resolvePath(rootDir, 'core', 'orchestrator.py');

  try {
    const result = await runPythonScript(
      orchestratorPath,
      ['--config', configPath],
      configDir,
      logFn
    );

    if (result.code === 0) {
      printSuccess(foundConfig.domains[0], foundConfig.size, getOutputDir(rootDir), logFn);
    } else {
      printError('Replay failed', logFn);
    }

    process.exit(result.code);

  } catch (error) {
    printError(error.message, logFn);
    process.exit(1);
  }
}

export { installCommand, listCommand, statusCommand, replayCommand };
