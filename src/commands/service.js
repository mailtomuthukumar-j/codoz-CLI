import inquirer from 'inquirer';
import chalk from 'chalk';
import ora from 'ora';
import { readFileSync, existsSync, readdirSync, writeFileSync } from 'fs';
import { join } from 'path';
import { spawn } from 'child_process';
import { v4 as uuidv4 } from 'uuid';

const BANNER = `
╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║   ██████╗ ██████╗ ███████╗██╗██████╗ ██╗ █████╗ ███╗   ██╗ ║
║   ██╔══██╗██╔══██╗██╔════╝██║██╔══██╗██║██╔══██╗████╗  ██║ ║
║   ██████╔╝██████╔╝███████╗██║██║  ██║██║███████║██╔██╗ ██║ ║
║   ██╔══██╗██╔══██╗╚════██║██║██║  ██║██║██╔══██║██║╚██╗██║ ║
║   ██████╔╝██████╔╝███████║██║██████╔╝██║██║  ██║██║ ╚████║ ║
║   ╚═════╝ ╚═════╝ ╚══════╝╚═╝╚═════╝ ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝ ║
║                                                           ║
║   AGENT v1.0.0 — Autonomous Dataset Generation           ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝
`;

function getUserDataDir() {
  const home = process.env.HOME || process.env.USERPROFILE || '.';
  const appData = process.env.APPDATA || process.env.HOME || '';
  if (process.platform === 'win32' && appData) {
    return join(appData, 'codoz-agent');
  }
  return join(home, '.codoz-agent');
}

function getOutputDir(rootDir) {
  return join(getUserDataDir(), 'output');
}

function getConfigPath(rootDir) {
  return join(process.cwd(), 'config.json');
}

async function installCommand(rootDir) {
  console.log(chalk.cyan(BANNER));

  const answers = await inquirer.prompt([
    {
      type: 'input',
      name: 'domainsInput',
      message: 'Enter domain(s) — comma-separated for multi-domain:',
      default: 'python, javascript',
      validate: (input) => {
        if (!input || input.trim().length === 0) {
          return 'Please enter at least one domain';
        }
        return true;
      }
    },
    {
      type: 'list',
      name: 'format',
      message: 'Select output format:',
      choices: ['JSON', 'CSV', 'TXT', 'ALL'],
      default: 'JSON'
    },
    {
      type: 'number',
      name: 'size',
      message: 'Dataset size per domain:',
      default: 500,
      validate: (input) => {
        if (input < 10 || input > 10000) {
          return 'Size must be between 10 and 10000';
        }
        return true;
      }
    },
    {
      type: 'confirm',
      name: 'includeSources',
      message: 'Include sources in dataset?',
      default: true
    },
    {
      type: 'confirm',
      name: 'vectorStore',
      message: 'Ingest into vector store (ChromaDB)?',
      default: false
    },
    {
      type: 'confirm',
      name: 'parallel',
      message: 'Run jobs in parallel?',
      default: true
    },
    {
      type: 'number',
      name: 'maxParallelJobs',
      message: 'Max parallel jobs:',
      default: 3,
      when: (answers) => answers.parallel === true,
      validate: (input) => {
        if (input < 1 || input > 10) {
          return 'Max parallel jobs must be between 1 and 10';
        }
        return true;
      }
    }
  ]);

  const domains = answers.domainsInput
    .split(',')
    .map(d => d.trim().toLowerCase())
    .filter(d => d.length > 0);

  if (domains.length === 0) {
    console.log(chalk.red('No valid domains entered. Exiting.'));
    process.exit(1);
  }

  const config = {
    domains: domains,
    format: answers.format,
    size: answers.size,
    includeSources: answers.includeSources,
    vectorStore: answers.vectorStore,
    parallel: answers.parallel,
    maxParallelJobs: answers.parallel ? (answers.maxParallelJobs || 3) : 1,
    jobId: uuidv4(),
    createdAt: new Date().toISOString()
  };

  console.log(chalk.cyan(`\n[CONFIG] Domains: ${config.domains.join(', ')}`));
  console.log(chalk.cyan(`[CONFIG] Format: ${config.format}`));
  console.log(chalk.cyan(`[CONFIG] Size: ${config.size} records per domain\n`));

  const configPath = getConfigPath(rootDir);
  const configDir = process.cwd();

  if (existsSync(configPath)) {
    const { overwrite } = await inquirer.prompt([
      {
        type: 'confirm',
        name: 'overwrite',
        message: 'config.json already exists. Overwrite?',
        default: false
      }
    ]);
    if (!overwrite) {
      console.log(chalk.yellow('Installation cancelled.'));
      return;
    }
  }

  writeFileSync(configPath, JSON.stringify(config, null, 2));
  console.log(chalk.green(`[CONFIG] Saved to ${configPath}`));

  const domainCount = config.domains.length;
  console.log(chalk.green(`
╔══════════════════════════════════╗
║   CODOZ AGENT — INITIALIZING     ║
║   Jobs: ${domainCount} domain${domainCount > 1 ? 's' : ''} · ${config.size} each     ║
╚══════════════════════════════════╝
  `));

  const spinner = ora({
    text: chalk.cyan('Starting pipeline...'),
    spinner: 'dots'
  }).start();

  const orchestratorPath = join(rootDir, 'core', 'orchestrator.py');
  
  if (!existsSync(orchestratorPath)) {
    spinner.fail();
    console.log(chalk.red(`[ERROR] orchestrator.py not found at: ${orchestratorPath}`));
    console.log(chalk.yellow('[TIP] Make sure you are in the correct directory.'));
    process.exit(1);
  }

  console.log(chalk.gray(`[DEBUG] Running: py "${orchestratorPath}" --config "${configPath}"`));

  const child = spawn('py', [orchestratorPath, '--config', configPath], {
    cwd: configDir,
    stdio: ['inherit', 'pipe', 'pipe'],
    shell: true
  });

  child.stdout.on('data', (data) => {
    process.stdout.write(data.toString());
  });

  child.stderr.on('data', (data) => {
    process.stderr.write(chalk.red(data.toString()));
  });

  child.on('close', (code) => {
    spinner.stop();
    
    const outputDir = getOutputDir(rootDir);
    
    if (code === 0) {
      console.log(chalk.green(`
╔═══════════════════════════════════════════════════════════╗
║                    PIPELINE COMPLETE                       ║
╠═══════════════════════════════════════════════════════════╣
║   Job ID: ${config.jobId}
║   Domains: ${config.domains.join(', ')}
║   Records: ${config.size} per domain
║   Output: ${outputDir}
╚═══════════════════════════════════════════════════════════╝
      `));
      
      console.log(chalk.cyan('View datasets: ') + chalk.white('codoz service list'));
      console.log(chalk.cyan('Check status: ') + chalk.white(`codoz service status ${config.jobId.substring(0, 8)}`));
    } else {
      console.log(chalk.red(`
╔═══════════════════════════════════════════════════════════╗
║                    PIPELINE FAILED                         ║
╠═══════════════════════════════════════════════════════════╣
║   Exit code: ${code}
╚═══════════════════════════════════════════════════════════╝
      `));
    }
    
    process.exit(code);
  });

  child.on('error', (err) => {
    spinner.fail();
    console.log(chalk.red(`[ERROR] Failed to start Python: ${err.message}`));
    console.log(chalk.yellow('[TIP] Make sure Python is installed and in PATH.'));
    process.exit(1);
  });
}

async function listCommand(rootDir) {
  const outputDir = getOutputDir(rootDir);
  
  console.log(chalk.cyan('\n  CODOZ AGENT — Generated Datasets\n'));
  
  if (!existsSync(outputDir)) {
    console.log(chalk.yellow('  No datasets found. Run "codoz service install" first.'));
    console.log('');
    return;
  }
  
  const subdirs = readdirSync(outputDir).filter(item => {
    return existsSync(join(outputDir, item, 'metadata.json'));
  });
  
  if (subdirs.length === 0) {
    console.log(chalk.yellow('  No datasets found.'));
    console.log('');
    return;
  }
  
  console.log('  ' + '─'.repeat(90));
  console.log(
    '  ' + 
    'Job ID'.padEnd(12) + 
    'Domain'.padEnd(15) + 
    'Records'.padEnd(10) + 
    'Format'.padEnd(10) + 
    'Quality'.padEnd(12) + 
    'Date'
  );
  console.log('  ' + '─'.repeat(90));
  
  for (const dir of subdirs) {
    try {
      const metadataPath = join(outputDir, dir, 'metadata.json');
      const metadata = JSON.parse(readFileSync(metadataPath, 'utf-8'));
      
      const jobId = metadata.job_id ? metadata.job_id.substring(0, 8) : 'N/A';
      const domain = (metadata.domain || 'N/A').padEnd(15);
      const records = String(metadata.total_records || 0).padEnd(10);
      const format = (metadata.format || 'N/A').padEnd(10);
      const quality = `${metadata.overall_score || 0}/100`.padEnd(12);
      const date = metadata.generated_at ? 
        new Date(metadata.generated_at).toLocaleDateString() : 'N/A';
      
      console.log(
        '  ' + 
        chalk.white(jobId) + 
        chalk.cyan(domain) + 
        chalk.white(records) + 
        chalk.yellow(format) + 
        chalk.green(quality) + 
        chalk.gray(date)
      );
    } catch (e) {
      console.log(chalk.gray(`  Skipping ${dir}: ${e.message}`));
    }
  }
  
  console.log('  ' + '─'.repeat(90));
  console.log(`  ${subdirs.length} dataset(s) found\n`);
}

async function statusCommand(jobId, rootDir) {
  const spinner = ora({
    text: chalk.cyan(`Checking status for ${jobId}...`),
    spinner: 'dots'
  }).start();
  
  const jobQueuePath = join(rootDir, 'core', 'job_queue.py');
  
  try {
    const { execSync } = await import('child_process');
    
    const result = execSync(
      `py "${jobQueuePath}" status ${jobId}`,
      { encoding: 'utf-8', cwd: rootDir }
    );
    
    spinner.stop();
    
    const job = JSON.parse(result);
    
    console.log(chalk.cyan('\n  Job Status\n'));
    console.log('  ' + '─'.repeat(50));
    console.log(`  Job ID:     ${chalk.white(job.job_id)}`);
    console.log(`  Domain:     ${chalk.cyan(job.domain)}`);
    console.log(`  Status:     ${getStatusColor(job.status)}`);
    console.log(`  Progress:   ${chalk.green(job.progress + '%')}`);
    console.log(`  Quality:    ${job.quality_score ? chalk.green(job.quality_score + '/100') : chalk.gray('N/A')}`);
    
    if (job.error_msg) {
      console.log(`  Error:      ${chalk.red(job.error_msg)}`);
    }
    
    if (job.result_path) {
      console.log(`  Output:     ${chalk.green(job.result_path)}`);
    }
    
    console.log('  ' + '─'.repeat(50));
    console.log('');
    
  } catch (error) {
    spinner.stop();
    console.log(chalk.red(`\n[ERROR] Job ${jobId} not found or database error\n`));
    console.log(chalk.gray(`  ${error.message}`));
  }
}

async function replayCommand(jobId, rootDir) {
  const outputDir = getOutputDir(rootDir);
  
  if (!existsSync(outputDir)) {
    console.log(chalk.red(`[ERROR] Output directory not found.`));
    return;
  }
  
  const subdirs = readdirSync(outputDir).filter(item => {
    return existsSync(join(outputDir, item, 'config.json'));
  });
  
  let foundConfig = null;
  let foundDir = null;
  
  for (const dir of subdirs) {
    const configPath = join(outputDir, dir, 'config.json');
    try {
      const config = JSON.parse(readFileSync(configPath, 'utf-8'));
      if (config.jobId === jobId || dir.includes(jobId)) {
        foundConfig = config;
        foundDir = dir;
        break;
      }
    } catch (e) {
      continue;
    }
  }
  
  if (!foundConfig) {
    console.log(chalk.red(`[ERROR] Could not find config for job ${jobId}`));
    return;
  }
  
  console.log(chalk.cyan(`\n[INFO] Found job: ${foundConfig.domains.join(', ')}`));
  
  const { confirm } = await inquirer.prompt([
    {
      type: 'confirm',
      name: 'confirm',
      message: `Replay job ${jobId}?`,
      default: true
    }
  ]);
  
  if (!confirm) {
    console.log(chalk.yellow('Replay cancelled.'));
    return;
  }
  
  foundConfig.jobId = uuidv4();
  foundConfig.createdAt = new Date().toISOString();
  
  const configPath = getConfigPath(rootDir);
  writeFileSync(configPath, JSON.stringify(foundConfig, null, 2));
  
  console.log(chalk.green(`\n[INFO] Replaying job with new ID: ${foundConfig.jobId}\n`));
  
  const orchestratorPath = join(rootDir, 'core', 'orchestrator.py');
  
  const child = spawn('py', [orchestratorPath, '--config', configPath], {
    cwd: process.cwd(),
    stdio: ['inherit', 'pipe', 'pipe'],
    shell: true
  });
  
  child.stdout.on('data', (data) => process.stdout.write(data.toString()));
  child.stderr.on('data', (data) => process.stderr.write(chalk.red(data.toString())));
  
  child.on('close', (code) => process.exit(code));
}

function getStatusColor(status) {
  const colors = {
    'pending': chalk.gray,
    'running': chalk.yellow,
    'done': chalk.green,
    'failed': chalk.red
  };
  const colorFn = colors[status] || chalk.white;
  return colorFn(status);
}

export { installCommand, listCommand, statusCommand, replayCommand };
