import { describe, expect, it } from 'vitest';

import { mentionsHandle, requestsFix } from './github-mention.js';

const BOT = '@nv-slang-bot';

describe('mentionsHandle', () => {
  it.each([
    ['@nv-slang-bot please look', 'at the start'],
    ['Hey @nv-slang-bot, please look', 'followed by punctuation'],
    ['cc @nv-slang-bot', 'at the end'],
    ['(@nv-slang-bot)', 'inside parentheses'],
    ['Hey @NV-Slang-Bot take a look', 'in another case'],
    ['line one\n@nv-slang-bot on line two', 'on a later line'],
    ['@nv-slang-bot.', 'followed by a full stop'],
    ['```x``` @nv-slang-bot please look', 'after an inline triple-backtick span'],
    ['\\`@nv-slang-bot\\` please review', 'between escaped (literal) backticks'],
    ['`@nv-slang-bot`` please look', 'after a backtick with no closer of the same length'],
    ['`code\\` @nv-slang-bot', 'after a code span that ends in a backslash'],
  ])('matches %j (%s)', (body) => {
    expect(mentionsHandle(body, BOT)).toBe(true);
  });

  it.each([
    ['@nv-slang-bot-x please look', 'a longer login'],
    ['@nv-slang-bot2 please look', 'a login with a trailing digit'],
    ['@nv-slang-bot_x please look', 'a trailing underscore'],
    ['mail foo@nv-slang-bot.com', 'an email-like address'],
    ['see shader-slang/@nv-slang-bot', 'a path segment'],
    ['run `@nv-slang-bot review` to start', 'inline code'],
    ['\\``@nv-slang-bot` review', 'a code span opened after an escaped backtick'],
    ['\\\\`@nv-slang-bot` review', 'a code span after an escaped backslash'],
    ['\\\\\\\\`@nv-slang-bot` review', 'a code span after two escaped backslashes'],
    ['```\n@nv-slang-bot review\n```', 'a fenced code block'],
    ['```ts\n@nv-slang-bot review\n```', 'a fenced code block with an info string'],
    ['~~~\n@nv-slang-bot review\n~~~', 'a tilde code fence'],
    ['```\n```not-a-close\n@nv-slang-bot review\n```', 'a fence after a line that cannot close it'],
    ['~~~\n~~~not-a-close\n@nv-slang-bot review\n~~~', 'a tilde fence after a line that cannot close it'],
    ['> @nv-slang-bot please fix\n\nThanks', 'a quoted line'],
    ['nv-slang-bot without the at sign', 'no @'],
    ['', 'an empty body'],
  ])('does not match %j (%s)', (body) => {
    expect(mentionsHandle(body, BOT)).toBe(false);
  });

  it('matches outside code even when the same text also appears inside code', () => {
    expect(mentionsHandle('`@nv-slang-bot` is the handle; @nv-slang-bot please look', BOT)).toBe(true);
  });

  it('accepts a configured handle without a leading @', () => {
    expect(mentionsHandle('Hey @nv-slang-bot', 'nv-slang-bot')).toBe(true);
  });

  it('treats regex metacharacters in the handle literally', () => {
    expect(mentionsHandle('Hey @a.b', '@a.b')).toBe(true);
    expect(mentionsHandle('Hey @axb', '@a.b')).toBe(false);
  });

  it('takes linear time on a long run of backticks', () => {
    // A backtracking span pattern needs about 20 s for this body; the scanner
    // needs a few milliseconds, so the bound fails only on a regression.
    // The run starts after text, so it is inline code and not a fence.
    const run = '`'.repeat(256 * 1024);
    const start = performance.now();
    expect(mentionsHandle(`see ${run} @nv-slang-bot`, BOT)).toBe(true);
    expect(mentionsHandle(`see ${run} @nv-slang-bot ${run}`, BOT)).toBe(false);
    expect(performance.now() - start).toBeLessThan(500);
  });

  it('returns false for an empty handle', () => {
    expect(mentionsHandle('Hey @', '')).toBe(false);
  });
});

describe('requestsFix', () => {
  it.each([
    ['@nv-slang-bot fix', 'the bare command'],
    ['@nv-slang-bot fix it, the repro above is enough', 'with a reason after it'],
    ['Thanks for the triage.\n@nv-slang-bot fix', 'on its own line after prose'],
    ['  @NV-SLANG-BOT Fix', 'in another case, after indentation'],
  ])('counts %j (%s)', (body) => {
    expect(requestsFix(body, BOT)).toBe(true);
  });

  it.each([
    ['@nv-slang-bot fixed?', 'a longer word'],
    ['please @nv-slang-bot fix', 'the handle not at the start of the line'],
    ['@nv-slang-bot\nfix', 'the word on the next line'],
    ['> @nv-slang-bot fix', 'a quoted earlier request'],
    ['`@nv-slang-bot fix`', 'inline code'],
    ['```\n@nv-slang-bot fix\n```', 'a code block'],
    ['@nv-slang-bot-x fix', 'a longer login'],
    ['@nv-slang-bot please look', 'a mention without the command'],
  ])('ignores %j (%s)', (body) => {
    expect(requestsFix(body, BOT)).toBe(false);
  });
});
