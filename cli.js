#!/usr/bin/env node

import { Command } from 'commander';
import { fileURLToPath } from 'url';
import { dirname } from 'path';
import chalk from 'chalk';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const ROOT_DIR = __dirname;

const program = new Command();

program
  .name('codoz')
  .description('CODOZ CLI — Autonomous AI Dataset Generation')
  .version('1.0.0');

program
  .command('service')
  .description('Manage dataset generation')
  .addCommand(
    program.command('install')
      .description('Generate a new dataset')
      .action(async () => {
        const { installCommand } = await import('./src/commands/service.js');
        await installCommand(ROOT_DIR);
      })
  )
  .addCommand(
    program.command('list')
      .description('List generated datasets')
      .action(async () => {
        const { listCommand } = await import('./src/commands/service.js');
        await listCommand(ROOT_DIR);
      })
  );

try {
  program.parse(process.argv);
} catch (error) {
  console.error(chalk.red(`Error: ${error.message}`));
  process.exit(1);
}

if (!process.argv.slice(2).length) {
  program.outputHelp();
}
