import type { Migration } from './index.js';

/**
 * Per-group scope of cross-session context (src/modules/cross-session-context):
 * 'thread' keeps each session's context inside its own thread, so nothing is
 * copied between sibling sessions of a conversation; 'conversation' is the
 * default behavior. NULL = 'conversation', so existing groups are unchanged.
 */
export const migration954: Migration = {
  version: 954,
  name: 'container-config-cross-session-context',
  async up(db) {
    await db.exec(`ALTER TABLE container_configs ADD COLUMN cross_session_context TEXT;`);
  },
};
