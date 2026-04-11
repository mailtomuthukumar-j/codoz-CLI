#!/usr/bin/env node

import { Command } from 'commander';
import { fileURLToPath } from 'url';
import { dirname } from 'path';
import chalk from 'chalk';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const ROOT_DIR = __dirname;

let DEBUG_MODE = false;

function debug(...args) {
  if (DEBUG_MODE) {
    console.log(chalk.gray(`[DEBUG]`), ...args);
  }
}

function debugError(...args) {
  if (DEBUG_MODE) {
    console.error(chalk.red(`[DEBUG]`), ...args);
  }
}

const program = new Command();

program
  .name('codoz')
  .description('CODOZ — Autonomous AI Dataset Generation CLI')
  .version('1.0.0')
  .option('-D, --debug', 'Enable debug mode with verbose logging')
  .hook('preAction', (thisCommand) => {
    DEBUG_MODE = thisCommand.opts().debug || false;
    debug(`CLI starting...`);
    debug(`Root: ${ROOT_DIR}`);
    debug(`CWD: ${process.cwd()}`);
  });

const serviceCmd = program
  .command('service')
  .description('Manage dataset generation services');

serviceCmd
  .command('install')
  .description('Generate a new dataset')
  .option('-D, --debug', 'Enable debug mode')
  .hook('preAction', (thisCommand) => {
    DEBUG_MODE = thisCommand.opts().debug || DEBUG_MODE;
  })
  .action(async () => {
    try {
      const { installCommand } = await import('./src/commands/service.js');
      await installCommand(ROOT_DIR, DEBUG_MODE ? consoleLogger : silentLogger);
    } catch (error) {
      console.error(chalk.red(`\n✖ Error: ${error.message}`));
      process.exit(1);
    }
  });

serviceCmd
  .command('list')
  .description('List all generated datasets')
  .action(async () => {
    try {
      const { listCommand } = await import('./src/commands/service.js');
      await listCommand(ROOT_DIR, DEBUG_MODE ? consoleLogger : silentLogger);
    } catch (error) {
      console.error(chalk.red(`\n✖ Error: ${error.message}`));
      process.exit(1);
    }
  });

serviceCmd
  .command('status <jobId>')
  .description('Check status of a dataset generation job')
  .action(async (jobId) => {
    try {
      const { statusCommand } = await import('./src/commands/service.js');
      await statusCommand(jobId, ROOT_DIR, DEBUG_MODE ? consoleLogger : silentLogger);
    } catch (error) {
      console.error(chalk.red(`\n✖ Error: ${error.message}`));
      process.exit(1);
    }
  });

serviceCmd
  .command('replay <jobId>')
  .description('Re-run a previous dataset generation')
  .option('-D, --debug', 'Enable debug mode')
  .hook('preAction', (thisCommand) => {
    DEBUG_MODE = thisCommand.opts().debug || DEBUG_MODE;
  })
  .action(async (jobId) => {
    try {
      const { replayCommand } = await import('./src/commands/service.js');
      await replayCommand(jobId, ROOT_DIR, DEBUG_MODE ? consoleLogger : silentLogger);
    } catch (error) {
      console.error(chalk.red(`\n✖ Error: ${error.message}`));
      process.exit(1);
    }
  });

try {
  program.parse(process.argv);
} catch (error) {
  console.error(chalk.red(`\n✖ Error: ${error.message}`));
  process.exit(1);
}

if (!process.argv.slice(2).length) {
  program.outputHelp();
}

function consoleLogger(level, message) {
  if (level === 'debug') debug(message);
  else if (level === 'info') console.log(message);
  else if (level === 'warn') console.warn(message);
  else if (level === 'error') console.error(message);
}

function silentLogger() {}
