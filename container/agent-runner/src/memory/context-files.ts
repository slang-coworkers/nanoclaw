import fs from 'fs';

export const MEMORY_INDEX_FILE = 'memory/index.md';
export const MEMORY_DEFINITION_FILE = 'memory/system/definition.md';
export const INSTRUCTIONS_PREPEND_FILE = 'instructions.prepend.md';

/**
 * Default ceiling for the whole rendered memory section. Claude Code replaces a
 * SessionStart hook output over 10,000 chars with a 2 KB preview. A provider
 * whose CLI takes more declares `memoryBudgetChars` in its runtime contract.
 */
export const MEMORY_HOOK_BUDGET_CHARS = 9_800;
/** When the files do not both fit, the share of the budget the index gets before the definition takes the rest. */
export const MEMORY_INDEX_SHARE = 0.55;
/** Budget for the agent-editable standing instructions, which load into every conversation. Never cut, only noted. */
export const INSTRUCTIONS_BUDGET_CHARS = 12_000;

/**
 * How this copy of the section reaches the agent. The agent is told which,
 * because the two differ in when the content refreshes: a session-start hook
 * re-reads the files for every new context window, while a system prompt is
 * pinned at the query that opened the turn.
 */
export type MemoryDelivery = 'session-start' | 'system-prompt';

const DELIVERY_LINE: Record<MemoryDelivery, string> = {
  'session-start': 'These files are loaded at startup, after clear, and after compaction:',
  // Re-read whenever the system prompt is rebuilt, but a follow-up pushed into
  // an already-open query reuses the pinned copy — so the agent is told to
  // re-read from disk rather than trust this copy after editing memory.
  'system-prompt':
    'These files were copied below when this turn began. After you edit a memory file, re-read it from disk rather than trusting the copy here:',
};

/**
 * Fork: the headings plus a short preamble that names the two files, says how
 * this copy arrived (see `MemoryDelivery`), and describes the OKF shape.
 */
export function composeMemorySection(
  indexText: string,
  definitionText: string,
  delivery: MemoryDelivery = 'session-start',
): string {
  return [
    '## Memory',
    '',
    DELIVERY_LINE[delivery],
    '',
    '- `/workspace/agent/memory/index.md` - top-level memory index and Core Memory',
    '- `/workspace/agent/memory/system/definition.md` - memory system behavior',
    '',
    'The files on disk are authoritative. Edit them directly; follow links from',
    'the index when more detail is relevant.',
    '',
    '`memory/` is an Open Knowledge Format (OKF) v0.1 bundle: one Markdown',
    'concept per file, opened by a short YAML frontmatter with a `type`',
    '(`index.md` and `log.md` are exempt; see the definition).',
    '',
    '### memory/index.md',
    '',
    indexText,
    '',
    '### memory/system/definition.md',
    '',
    definitionText,
    '',
  ].join('\n');
}

/** The longer of the two preambles, so a budget holds for either copy and upkeep measures what the renderer cuts. */
export const MEMORY_SECTION_OVERHEAD_CHARS = Math.max(
  composeMemorySection('', '', 'session-start').length,
  composeMemorySection('', '', 'system-prompt').length,
);

/** Far above every budget, so only a runaway file is read in part. */
const MAX_READ_BYTES = 256 * 1024;

export interface ContextFile {
  /** Trimmed, as it is shown to the agent. */
  readonly content: string;
  /** Exact for a complete read; scaled up from the part that was read otherwise. */
  readonly chars: number;
  readonly complete: boolean;
}

/** Read a context file, or undefined when it is missing, unreadable or not a regular file. */
export function readContextFile(filePath: string): ContextFile | undefined {
  let fd: number | undefined;
  try {
    // O_NONBLOCK: the agent can put anything at this path, and a blocking open
    // of a writer-less FIFO would hang the runner.
    fd = fs.openSync(filePath, fs.constants.O_RDONLY | fs.constants.O_NONBLOCK);
    const stat = fs.fstatSync(fd);
    if (!stat.isFile()) return undefined;

    // To the end of the file, not to the size above: another session may be writing it.
    const buffer = Buffer.alloc(MAX_READ_BYTES + 1);
    let bytes = 0;
    while (bytes < buffer.length) {
      const read = fs.readSync(fd, buffer, bytes, buffer.length - bytes, null);
      if (read === 0) break;
      bytes += read;
    }
    const raw = buffer.toString('utf-8', 0, bytes);
    const content = raw.trim();
    const complete = bytes <= MAX_READ_BYTES;
    const chars = complete ? content.length : Math.round((raw.length * Math.max(stat.size, bytes)) / bytes);
    return { content, chars, complete };
  } catch {
    return undefined;
  } finally {
    if (fd !== undefined) fs.closeSync(fd);
  }
}
