import fs from 'fs';
import path from 'path';

import {
  composeMemorySection,
  MEMORY_DEFINITION_FILE,
  MEMORY_HOOK_BUDGET_CHARS,
  MEMORY_INDEX_FILE,
  MEMORY_INDEX_SHARE,
  MEMORY_SECTION_OVERHEAD_CHARS,
  readContextFile,
  type ContextFile,
  type MemoryDelivery,
} from './context-files.js';

export type { MemoryDelivery } from './context-files.js';

export const MEMORY_TRUNCATION_MARKER = '[TRUNCATED:';

/**
 * Ceiling for the system-prompt copy. No CLI cuts a system prompt the way
 * Claude Code cuts hook output, so it gets the room upstream gives an uncapped
 * CLI (`memoryBudgetChars: 32_000`), about what the old 16,000-per-file cap
 * allowed.
 */
export const SYSTEM_PROMPT_MEMORY_BUDGET_CHARS = 32_000;

export interface MemorySectionOptions {
  /** Total output ceiling, for a CLI without the default's hook cap. */
  budgetChars?: number;
  delivery?: MemoryDelivery;
}

/**
 * Render the two always-loaded memory files inside the container. Host-side
 * composers never read agent-controlled memory.
 */
export function renderMemorySection(baseDir = '/workspace/agent', options: MemorySectionOptions = {}): string {
  const budget = options.budgetChars ?? MEMORY_HOOK_BUDGET_CHARS;
  const section = (name: string): MemoryText => {
    const filePath = path.join(baseDir, name);
    return memoryText(filePath, readContextFile(filePath), budget, options.delivery);
  };
  const index = section(MEMORY_INDEX_FILE);
  const definition = section(MEMORY_DEFINITION_FILE);

  const room = budget - MEMORY_SECTION_OVERHEAD_CHARS;
  // The index gets its share, and whatever a small definition leaves unused.
  const definitionNeeded = definition.complete ? definition.text.length : Infinity;
  const indexBudget = Math.max(Math.round(budget * MEMORY_INDEX_SHARE), room - definitionNeeded);
  const indexText = fitToRoom(index, indexBudget);
  return composeMemorySection(indexText, fitToRoom(definition, room - indexText.length), options.delivery);
}

/**
 * The system-prompt copy of the section, for providers whose harness has no
 * session-start mechanism to hook (`registerMemorySessionHook` returned false).
 *
 * Undefined when there is no memory tree yet: a heading promising two files
 * that do not exist is worse than no heading. Callers scaffold first, so in
 * practice this only returns undefined if the workspace is not writable.
 */
export function memoryContextForSystemPrompt(
  baseDir = '/workspace/agent',
  budgetChars = SYSTEM_PROMPT_MEMORY_BUDGET_CHARS,
): string | undefined {
  if (!fs.existsSync(path.join(baseDir, 'memory', 'index.md'))) return undefined;
  return renderMemorySection(baseDir, { budgetChars, delivery: 'system-prompt' });
}

/**
 * Join the memory section onto a system-prompt addendum. Every rebuild of
 * `instructions` goes through this, so a refresh cannot drop memory.
 */
export function appendMemorySection(instructions: string, memorySection?: string): string {
  return memorySection ? `${instructions}\n\n${memorySection}` : instructions;
}

interface MemoryText {
  readonly text: string;
  readonly complete: boolean;
  /** Put in front of the text when not all of it can be shown. */
  readonly notice: string;
}

function memoryText(
  filePath: string,
  file: ContextFile | undefined,
  budget: number,
  delivery?: MemoryDelivery,
): MemoryText {
  // Fork: not "during this hook invocation" — the system-prompt copy is not one.
  if (!file) return { text: '(unavailable — could not read the file)', complete: true, notice: '' };
  const limit = delivery === 'system-prompt' ? 'system-prompt' : 'hook';
  return {
    text: file.content,
    complete: file.complete,
    notice:
      `${MEMORY_TRUNCATION_MARKER} Combined startup memory exceeded the ${budget.toLocaleString('en-US')}-char ${limit} limit, ` +
      `so this ${file.chars.toLocaleString('en-US')}-char file was cut here to keep the rest of startup memory intact. ` +
      `Read ${filePath} in full from disk so you do not miss context.]`,
  };
}

/** The notice goes first: a cut file's end is where an agent is least likely to look. */
function fitToRoom({ text, complete, notice }: MemoryText, room: number): string {
  return complete && text.length <= room ? text : sliceChars(`${notice}\n${text}`, room);
}

/** Slice without leaving half of a surrogate pair at the end. */
function sliceChars(text: string, max: number): string {
  if (text.length <= max) return text;
  if (max <= 0) return '';
  const last = text.charCodeAt(max - 1);
  return text.slice(0, last >= 0xd800 && last <= 0xdbff ? max - 1 : max);
}
