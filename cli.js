#!/usr/bin/env node

import { Command } from 'commander';
import inquirer from 'inquirer';
import chalk from 'chalk';
import ora from 'ora';
import { readFileSync, existsSync, readdirSync } from 'fs';
import { join, basename } from 'path';
import { spawn } from 'child_process';
import { v4 as uuidv4 } from 'uuid';
import { fileURLToPath } from 'url';
import { dirname } from 'path';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

// DEBUG: Log startup
console.log('[DEBUG] CODOZ CLI v2.0.0 starting at', new Date().toISOString());
console.log('[DEBUG] Working directory:', process.cwd());
console.log('[DEBUG] CLI directory:', __dirname);

const program = new Command();

program
  .name('codoz')
  .description('CODOZ AGENT — Autonomous Multi-Agent AI Dataset Generation System')
  .version('2.0.0');

program
  .command('service')
  .description('Manage CODOZ dataset generation services')
  .addCommand(
    new Command('install')
      .description('Start interactive dataset generation')
      .action(installCommand)
  )
  .addCommand(
    new Command('list')
      .description('List all generated datasets')
      .action(listCommand)
  )
  .addCommand(
    new Command('status')
      .description('Show status of a specific job')
      .argument('<jobId>', 'Job ID to check')
      .action(statusCommand)
  )
  .addCommand(
    new Command('replay')
      .description('Re-run a completed job')
      .argument('<jobId>', 'Job ID to replay')
      .action(replayCommand)
  );

async function installCommand() {
  console.log(chalk.cyan(`
╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║   ██████╗ ██████╗ ███████╗██╗██████╗ ██╗ █████╗ ███╗   ██╗ ║
║   ██╔══██╗██╔══██╗██╔════╝██║██╔══██╗██║██╔══██╗████╗  ██║ ║
║   ██████╔╝██████╔╝███████╗██║██║  ██║██║███████║██╔██╗ ██║ ║
║   ██╔══██╗██╔══██╗╚════██║██║██║  ██║██║██╔══██║██║╚██╗██║ ║
║   ██████╔╝██████╔╝███████║██║██████╔╝██║██║  ██║██║ ╚████║ ║
║   ╚═════╝ ╚═════╝ ╚══════╝╚═╝╚═════╝ ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝ ║
║                                                           ║
║   AGENT v2.0.0 — Autonomous Dataset Generation           ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝
  `));

  try {
    const answers = await inquirer.prompt([
      {
        type: 'input',
        name: 'domains',
        message: 'Enter domain(s) — comma-separated for multi-domain:',
        validate: (input) => {
          const strInput = String(input || '');
          if (!strInput || strInput.trim().length === 0) {
            return 'Please enter at least one domain';
          }
          const domains = strInput.split(',').map(d => String(d).trim()).filter(d => d);
          if (domains.length === 0) {
            return 'Please enter at least one valid domain';
          }
          console.log('[DEBUG] validate input type:', typeof input, '| value:', input);
          return true;
        },
        filter: (input) => {
          const strInput = String(input || '');
          const domains = strInput.split(',').map(d => String(d).trim()).filter(d => d);
          console.log('[DEBUG] filter input type:', typeof input, '| raw input:', input);
          console.log('[DEBUG] filter output:', JSON.stringify(domains));
          return domains;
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

    console.log('[DEBUG] answers.domains type:', typeof answers.domains);
    console.log('[DEBUG] answers.domains value:', answers.domains);
    console.log('[DEBUG] Array.isArray(answers.domains):', Array.isArray(answers.domains));

    const config = {
      domains: Array.isArray(answers.domains) ? answers.domains : [String(answers.domains)],
      format: answers.format,
      size: answers.size,
      includeSources: answers.includeSources,
      vectorStore: answers.vectorStore,
      parallel: answers.parallel,
      maxParallelJobs: answers.parallel ? (answers.maxParallelJobs || 3) : 1,
      jobId: uuidv4(),
      createdAt: new Date().toISOString()
    };

    console.log('[DEBUG] config.domains:', JSON.stringify(config.domains));

    const configPath = join(process.cwd(), 'config.json');
    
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

    require('fs').writeFileSync(configPath, JSON.stringify(config, null, 2));

    const domainCount = config.domains.length;
    const banner = chalk.green(`
╔══════════════════════════════════╗
║   CODOZ AGENT — INITIALIZING     ║
║   Jobs: ${domainCount} domain${domainCount > 1 ? 's' : ''} · ${config.size} each     ║
╚══════════════════════════════════╝
    `);
    console.log(banner);

    const spinner = ora({
      text: chalk.cyan('Starting pipeline...'),
      spinner: 'dots'
    }).start();

    const orchestratorPath = join(__dirname, 'core', 'orchestrator.py');
    
    const child = spawn('py', ['core/orchestrator.py', '--config', configPath], {
      cwd: process.cwd(),
      stdio: ['inherit', 'pipe', 'pipe']
    });

    child.stdout.on('data', (data) => {
      const output = data.toString();
      process.stdout.write(output);
    });

    child.stderr.on('data', (data) => {
      const output = data.toString();
      process.stderr.write(chalk.red(output));
    });

    child.on('close', (code) => {
      spinner.stop();
      
      if (code === 0) {
        const outputDir = join(process.cwd(), 'output');
        
        console.log(chalk.green(`
╔═══════════════════════════════════════════════════════════╗
║                    ✅ PIPELINE COMPLETE                  ║
╠═══════════════════════════════════════════════════════════╣
║   Job ID: ${config.jobId}
║   Domains: ${config.domains.join(', ')}
║   Records: ${config.size} per domain
║   Output: ${outputDir}
╚═══════════════════════════════════════════════════════════╝
        `));
        
        console.log(chalk.cyan('View datasets: ') + chalk.white('codoz service list'));
        console.log(chalk.cyan('Check status: ') + chalk.white(`codoz service status ${config.jobId}`));
        
      } else {
        console.log(chalk.red(`
╔═══════════════════════════════════════════════════════════╗
║                    ❌ PIPELINE FAILED                     ║
╠═══════════════════════════════════════════════════════════╣
║   Exit code: ${code}
║   Log file: logs/codoz.log
╚═══════════════════════════════════════════════════════════╝
        `));
      }
      
      process.exit(code);
    });

  } catch (error) {
    console.error(chalk.red(`\nError: ${error.message}`));
    process.exit(1);
  }
}

async function listCommand() {
  let outputDir;
  
  try {
    const { execSync } = await import('child_process');
    outputDir = execSync('py cli_helper.py output_dir', { encoding: 'utf-8', cwd: process.cwd() }).trim();
  } catch (e) {
    outputDir = join(process.cwd(), 'output');
  }
  
  if (!existsSync(outputDir)) {
    console.log(chalk.yellow('No datasets found. Run "codoz service install" first.'));
    return;
  }
  
  const subdirs = readdirSync(outputDir).filter(item => {
    return existsSync(join(outputDir, item, 'metadata.json'));
  });
  
  if (subdirs.length === 0) {
    console.log(chalk.yellow('No datasets found.'));
    return;
  }
  
  console.log(chalk.cyan('\n  CODOZ AGENT — Generated Datasets\n'));
  console.log('  ' + '─'.repeat(90));
  console.log(
    chalk.bold('  ') + 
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

async function statusCommand(jobId) {
  const spinner = ora({
    text: chalk.cyan(`Checking status for ${jobId}...`),
    spinner: 'dots'
  }).start();
  
  try {
    const { execSync } = await import('child_process');
    
    const result = execSync(
      `py core/job_queue.py status ${jobId}`,
      { encoding: 'utf-8' }
    );
    
    spinner.stop();
    
    const job = JSON.parse(result);
    
    console.log(chalk.cyan('\n  Job Status\n'));
    console.log('  ' + '─'.repeat(50));
    console.log(`  Job ID:     ${chalk.white(job.job_id)}`);
    console.log(`  Domain:     ${chalk.cyan(job.domain)}`);
    console.log(`  Status:     ${getStatusColor(job.status, job.status)}`);
    console.log(`  Progress:   ${chalk.green(job.progress + '%')}`);
    console.log(`  Quality:    ${job.quality_score ? chalk.green(job.quality_score + '/100') : chalk.gray('N/A')}`);
    
    if (job.error_msg) {
      console.log(`  Error:      ${chalk.red(job.error_msg)}`);
    }
    
    if (job.result_path) {
      console.log(`  Output:     ${chalk.green(job.result_path)}`);
    }
    
    console.log('  ' + '─'.repeat(50));
    
    const agentState = job.agent_state || {};
    if (Object.keys(agentState).length > 0) {
      console.log(chalk.cyan('\n  Agent States:\n'));
      for (const [agent, state] of Object.entries(agentState)) {
        console.log(`    ${agent.padEnd(15)} ${getStatusColor(state, state)}`);
      }
    }
    
    console.log('');
    
  } catch (error) {
    spinner.stop();
    console.log(chalk.red(`\nError: Job ${jobId} not found or database error\n`));
  }
}

async function replayCommand(jobId) {
  let outputDir;
  
  try {
    const { execSync } = await import('child_process');
    outputDir = execSync('py cli_helper.py output_dir', { encoding: 'utf-8', cwd: process.cwd() }).trim();
  } catch (e) {
    outputDir = join(process.cwd(), 'output');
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
    console.log(chalk.red(`Error: Could not find config for job ${jobId}`));
    return;
  }
  
  const { confirm } = await inquirer.prompt([
    {
      type: 'confirm',
      name: 'confirm',
      message: `Replay job ${jobId} (${foundConfig.domains.join(', ')})?`,
      default: true
    }
  ]);
  
  if (!confirm) {
    console.log(chalk.yellow('Replay cancelled.'));
    return;
  }
  
  foundConfig.jobId = uuidv4();
  foundConfig.createdAt = new Date().toISOString();
  
  const configPath = join(process.cwd(), 'config.json');
  require('fs').writeFileSync(configPath, JSON.stringify(foundConfig, null, 2));
  
  console.log(chalk.green(`\nReplaying job with new ID: ${foundConfig.jobId}\n`));
  
  const child = spawn('py', ['core/orchestrator.py', '--config', configPath], {
    cwd: process.cwd(),
    stdio: ['inherit', 'pipe', 'pipe']
  });
  
  child.stdout.on('data', (data) => process.stdout.write(data.toString()));
  child.stderr.on('data', (data) => process.stderr.write(data.toString()));
  
  child.on('close', (code) => process.exit(code));
}

function getStatusColor(status, text) {
  const colors = {
    'pending': chalk.gray,
    'running': chalk.yellow,
    'done': chalk.green,
    'failed': chalk.red
  };
  return (colors[status] || chalk.white)(text);
}

try {
  program.parse(process.argv);
} catch (error) {
  console.error(chalk.red(`Error: ${error.message}`));
  process.exit(1);
}
