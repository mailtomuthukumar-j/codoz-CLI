#!/usr/bin/env node

import { Command } from 'commander';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';
import { existsSync, readFileSync } from 'fs';
import chalk from 'chalk';
import ora from 'ora';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const ROOT_DIR = __dirname;

const program = new Command();

console.log(chalk.cyan('[CODOZ] CLI starting...'));
console.log(chalk.gray(`  Root: ${ROOT_DIR}`));
console.log(chalk.gray(`  CWD: ${process.cwd()}`));

program
  .name('codoz')
  .description('CODOZ AGENT — Autonomous Multi-Agent AI Dataset Generation System')
  .version('1.0.0');

const serviceCmd = program
  .command('service')
  .description('Manage CODOZ dataset generation services');

serviceCmd
  .command('install')
  .description('Start interactive dataset generation')
  .action(async () => {
    try {
      const { installCommand } = await import('./src/commands/service.js');
      await installCommand(ROOT_DIR);
    } catch (error) {
      console.error(chalk.red(`[ERROR] Failed to load service install: ${error.message}`));
      process.exit(1);
    }
  });

serviceCmd
  .command('list')
  .description('List all generated datasets')
  .action(async () => {
    try {
      const { listCommand } = await import('./src/commands/service.js');
      await listCommand(ROOT_DIR);
    } catch (error) {
      console.error(chalk.red(`[ERROR] Failed to load service list: ${error.message}`));
      process.exit(1);
    }
  });

serviceCmd
  .command('status <jobId>')
  .description('Show status of a specific job')
  .action(async (jobId) => {
    try {
      const { statusCommand } = await import('./src/commands/service.js');
      await statusCommand(jobId, ROOT_DIR);
    } catch (error) {
      console.error(chalk.red(`[ERROR] Failed to load service status: ${error.message}`));
      process.exit(1);
    }
  });

serviceCmd
  .command('replay <jobId>')
  .description('Re-run a completed job')
  .action(async (jobId) => {
    try {
      const { replayCommand } = await import('./src/commands/service.js');
      await replayCommand(jobId, ROOT_DIR);
    } catch (error) {
      console.error(chalk.red(`[ERROR] Failed to load service replay: ${error.message}`));
      process.exit(1);
    }
  });

try {
  program.parse(process.argv);
} catch (error) {
  console.error(chalk.red(`[ERROR] ${error.message}`));
  process.exit(1);
}

if (!process.argv.slice(2).length) {
  program.outputHelp();
}
