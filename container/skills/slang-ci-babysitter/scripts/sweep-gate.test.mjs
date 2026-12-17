// Tests for the wake decision in sweep-gate.mjs. Importing the script does not
// run the sweep (main() is guarded on argv[1]), so these tests drive the pure
// helpers with fixture payloads shaped like the entries the sweep emits.
//
// Run with: node --test 'container/skills/slang-ci-babysitter/scripts/*.test.mjs'
import test, { after } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {
  decideWake, fingerprintPr, sleepSummary, errorGate,
  logExcerpt, triageRequest, triageTargets, startTriageShadow, runTriage,
} from './sweep-gate.mjs';

const check = (name) => ({ name, id: 1, target_url: null });

// A floor entry as exclusionFieldsForFloor builds it, with overrides.
const prEntry = (number, overrides = {}) => ({
  number,
  title: 'PR ' + number,
  updatedAt: '2026-10-15T00:00:00Z',
  inFloor: true,
  hasNewActivity: false,
  fullScan: false,
  headSha: 'sha-' + number,
  exclusionChecked: true,
  mergeStateStatus: 'BLOCKED',
  excludedChecks: [],
  signatureMismatches: [],
  baseSkewChecks: [],
  baseSkewVerificationSkipped: [],
  blockedChecks: [],
  actionableFailingChecks: [],
  allFailuresExcluded: false,
  onlyBlocked: false,
  ...overrides,
});

const summary = (prs, extra = {}) => ({ driftCheck: { status: 'ok' }, prs, evicted: [], ...extra });

const reasonsFor = (result, number) => result.wakeReasons.filter((r) => r.number === number).map((r) => r.reason);

test('no failing checks on any selected PR: asleep, nothing tracked', () => {
  const r = decideWake(summary([prEntry(1), prEntry(2)]), null);
  assert.equal(r.wakeAgent, false);
  assert.deepEqual(r.wakeReasons, []);
  assert.deepEqual(r.nextState.prs, {});
});

test('failing check explained by the tracked-regression ledger: asleep', () => {
  const pr = prEntry(10, {
    excludedChecks: [{ name: 'test-slang', issue: 13024 }],
    allFailuresExcluded: true,
  });
  const r = decideWake(summary([pr]), null);
  assert.equal(r.wakeAgent, false);
  assert.deepEqual(r.nextState.prs, {});
});

test('failing check explained as base-skew needs-rebase: asleep', () => {
  const pr = prEntry(11, {
    baseSkewChecks: [{ name: 'SlangPy Tests', landingPr: 12986, verdict: 'needs-rebase' }],
    allFailuresExcluded: true,
  });
  assert.equal(decideWake(summary([pr]), null).wakeAgent, false);
});

test('failing check nothing explains: wake with the PR number and check names', () => {
  const pr = prEntry(12, { actionableFailingChecks: [check('build-linux'), check('test-slang')] });
  const r = decideWake(summary([pr]), null);
  assert.equal(r.wakeAgent, true);
  assert.deepEqual(r.wakeReasons, [
    { number: 12, reason: 'failing-unexcluded', checks: ['build-linux', 'test-slang'] },
  ]);
  assert.deepEqual(r.nextState.prs['12'], {
    headSha: 'sha-12',
    failing: ['build-linux', 'test-slang'],
    blocked: [],
    rollupUnexplained: false,
  });
});

test('same failing PR as the previous fire: still wakes while it is red', () => {
  const pr = prEntry(12, { actionableFailingChecks: [check('build-linux')] });
  const first = decideWake(summary([pr]), null);
  const second = decideWake(summary([pr]), first.nextState);
  assert.equal(second.wakeAgent, true);
  assert.deepEqual(reasonsFor(second, 12), ['failing-unexcluded']);
  assert.deepEqual(second.nextState, first.nextState);
});

test('tracked PR whose head moved: wake even when the new head is clean', () => {
  const red = prEntry(13, { actionableFailingChecks: [check('build-linux')] });
  const previous = decideWake(summary([red]), null).nextState;
  const pushed = prEntry(13, { headSha: 'sha-13-b' });
  const r = decideWake(summary([pushed]), previous);
  assert.equal(r.wakeAgent, true);
  assert.deepEqual(r.wakeReasons, [
    { number: 13, reason: 'tracked-head-changed', from: 'sha-13', to: 'sha-13-b' },
  ]);
  assert.deepEqual(r.nextState.prs, {}, 'a clean PR drops out of the tracked set');
});

test('tracked PR whose failures cleared on the same head: wake once, then asleep', () => {
  const red = prEntry(14, { actionableFailingChecks: [check('test-slang')] });
  const previous = decideWake(summary([red]), null).nextState;
  const cleared = decideWake(summary([prEntry(14)]), previous);
  assert.equal(cleared.wakeAgent, true);
  assert.deepEqual(cleared.wakeReasons, [{ number: 14, reason: 'tracked-failures-cleared', checks: ['test-slang'] }]);
  const quiet = decideWake(summary([prEntry(14)]), cleared.nextState);
  assert.equal(quiet.wakeAgent, false);
});

test('untracked PR whose head moved while green: asleep', () => {
  const previous = decideWake(summary([prEntry(15)]), null).nextState;
  const r = decideWake(summary([prEntry(15, { headSha: 'sha-15-b' })]), previous);
  assert.equal(r.wakeAgent, false);
});

test('blocked check wakes when it first appears, then stays quiet while unchanged', () => {
  const blocked = prEntry(16, {
    blockedChecks: [{ name: 'falcor-build-approval-gate', status: 'waiting', id: 5 }],
    onlyBlocked: true,
  });
  const first = decideWake(summary([blocked]), null);
  assert.equal(first.wakeAgent, true);
  assert.deepEqual(first.wakeReasons, [{ number: 16, reason: 'newly-blocked', checks: ['falcor-build-approval-gate'] }]);
  const second = decideWake(summary([blocked]), first.nextState);
  assert.equal(second.wakeAgent, false);
  assert.deepEqual(second.nextState.prs['16'].blocked, ['falcor-build-approval-gate']);
});

test('unexplained non-green rollup on a full-scan tail entry: wake', () => {
  const pr = prEntry(17, { exclusionChecked: false, fullScan: true, rollup: 'FAILURE', rollupUnexplained: true });
  const r = decideWake(summary([pr]), null);
  assert.equal(r.wakeAgent, true);
  assert.deepEqual(reasonsFor(r, 17), ['rollup-unexplained']);
});

test('merge-queue eviction with unexplained failing jobs: wake once per eviction run', () => {
  const evicted = [{
    number: 18, mergeGroupRunId: 900, workflow: 'CI', conclusion: 'failure',
    exclusionChecked: true, excludedChecks: [], blockedChecks: [],
    actionableFailingChecks: [check('test-slang')], allFailuresExcluded: false,
  }];
  const first = decideWake(summary([], { evicted }), null);
  assert.equal(first.wakeAgent, true);
  assert.deepEqual(first.wakeReasons, [{ number: 18, reason: 'evicted-from-merge-queue', runId: 900, checks: ['test-slang'] }]);
  assert.deepEqual(first.nextState.evictedRunIds, [900]);
  const second = decideWake(summary([], { evicted }), first.nextState);
  assert.equal(second.wakeAgent, false);
  const again = decideWake(summary([], { evicted: [{ ...evicted[0], mergeGroupRunId: 901 }] }), second.nextState);
  assert.equal(again.wakeAgent, true, 'a new eviction run of the same PR is a new decision');
});

test('merge-queue eviction fully explained by the ledger: asleep', () => {
  const evicted = [{
    number: 19, mergeGroupRunId: 910, exclusionChecked: true,
    excludedChecks: [{ name: 'test-slang', issue: 13024 }], blockedChecks: [],
    actionableFailingChecks: [], allFailuresExcluded: true,
  }];
  assert.equal(decideWake(summary([], { evicted }), null).wakeAgent, false);
});

test('eviction whose jobs could not be fetched, or an eviction-scan error: wake', () => {
  const unknown = [{ number: 20, mergeGroupRunId: 920, exclusionChecked: false, jobsError: 'GitHub API 502' }];
  assert.deepEqual(reasonsFor(decideWake(summary([], { evicted: unknown }), null), 20), ['evicted-from-merge-queue']);
  const r = decideWake(summary([], { evicted: [{ error: 'GitHub API 503 for /actions/runs' }] }), null);
  assert.equal(r.wakeAgent, true);
  assert.equal(r.wakeReasons[0].reason, 'evicted-scan-error');
});

test('deployment drift wakes on every fire; unknown drift status does not', () => {
  const drift = decideWake(summary([], { driftCheck: { status: 'drift', deployedHash: 'a', onDiskHash: 'b' } }), null);
  assert.deepEqual(drift.wakeReasons, [{ number: null, reason: 'deployment-drift' }]);
  const unknown = decideWake(summary([], { driftCheck: { status: 'unknown', reason: 'never stamped' } }), null);
  assert.equal(unknown.wakeAgent, false);
});

test('fingerprintPr sorts names and accepts bare-name tail shapes', () => {
  const fp = fingerprintPr({ headSha: 'h', actionableFailingChecks: ['b', { name: 'a' }], blockedChecks: [{ name: 'z' }] });
  assert.deepEqual(fp, { headSha: 'h', failing: ['a', 'b'], blocked: ['z'], rollupUnexplained: false });
});

test('sleepSummary carries counts only, no per-PR entries', () => {
  const data = {
    totalNonDraft: 135, prCount: 22, mode: 'floor+activity', driftCheck: { status: 'ok' },
    floorCheckRunErrors: 0, activityErrors: 0,
    exclusions: { activeCount: 2, loadError: null, prsWithBlockedChecks: 1 },
    prs: [prEntry(1, { excludedChecks: [{ name: 'x', issue: 1 }], allFailuresExcluded: true }), prEntry(2)],
    evicted: [],
  };
  const out = sleepSummary(data, { prs: {}, evictedRunIds: [] });
  assert.equal(out.prsWithFailures, 1);
  assert.equal(out.prsAllFailuresExcluded, 1);
  assert.equal(out.trackedPrs, 0);
  assert.equal('prs' in out, false);
  for (const v of Object.values(out)) assert.ok(v === null || typeof v !== 'object', 'summary values are scalars');
});

test('error path wakes and carries the message', () => {
  const out = errorGate({ status: 'ok' }, new Error('GitHub API 502 Bad Gateway for /pulls'));
  assert.equal(out.wakeAgent, true);
  assert.equal(out.data.error, 'GitHub API 502 Bad Gateway for /pulls');
});

// --- CI triage decision (shadow) -------------------------------------------

// A stand-in for hooks/lib/decide.sh: `--mode` prints `mode`; a call appends
// its arguments and its stdin to files in `dir`.
const fakeRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'ci-triage-'));
after(() => fs.rmSync(fakeRoot, { recursive: true, force: true }));
const fakeDecide = (mode) => {
  const dir = fs.mkdtempSync(path.join(fakeRoot, 'decide-'));
  const script = path.join(dir, 'decide.sh');
  fs.writeFileSync(script, `if [ "$1" = --mode ]; then echo ${mode}; exit 0; fi\n` +
    `echo "$*" >> ${dir}/args\ncat >> ${dir}/stdin\necho >> ${dir}/stdin\n`);
  return { dir, script, calls: () => (fs.existsSync(dir + '/args') ? fs.readFileSync(dir + '/args', 'utf8').trim().split('\n') : []) };
};

test('triageTargets asks once per failing check and head, skipping check-ci and checks without a job log', () => {
  const pr = prEntry(30, {
    actionableFailingChecks: [check('build-linux'), { name: 'check-ci', id: 2 }, { name: 'SlangPy Tests', id: null }, 'tail-name'],
  });
  assert.deepEqual(triageTargets(summary([pr]), null), [{ number: 30, name: 'build-linux', id: 1 }]);
  const previous = decideWake(summary([pr]), null).nextState;
  assert.deepEqual(triageTargets(summary([pr]), previous), [], 'still red on the same head: asked at the previous fire');
  const pushed = prEntry(30, { headSha: 'sha-30-b', actionableFailingChecks: [check('build-linux')] });
  assert.equal(triageTargets(summary([pushed]), previous).length, 1, 'a new head is a new question');
  const many = prEntry(31, { actionableFailingChecks: Array.from({ length: 25 }, (_, i) => ({ name: 'job-' + i, id: i + 1 })) });
  assert.equal(triageTargets(summary([many]), null).length, 10, 'capped per fire');
});

test('logExcerpt keeps the lines around the errors and drops timestamps, script echoes and action records', () => {
  const log = [
    '2026-12-01T10:00:00.1234567Z \u001b[36;1mecho "::error::disk is full"\u001b[0m',
    '2026-12-01T10:00:01.0000000Z passed test: \'tests/spirv/abort.slang\'',
    ...Array.from({ length: 50 }, (_, i) => `2026-12-01T10:00:02.0000000Z step output ${i}`),
    '2026-12-01T10:00:03.0000000Z FAILED test: \'tests/bugs/gh-1.slang\'',
    '2026-12-01T10:00:04.0000000Z ##[error]Process completed with exit code 1.',
    '2026-12-01T10:00:05.0000000Z ##[end-action id=x;outcome=failure;conclusion=failure]',
  ].join('\n');
  const out = logExcerpt(log);
  assert.match(out, /^\.\.\.|step output 47/);
  assert.match(out, /FAILED test: 'tests\/bugs\/gh-1\.slang'\n##\[error\]Process completed/);
  for (const gone of ['2026-12-01T', 'disk is full', 'abort.slang', 'end-action', 'step output 10']) assert.ok(!out.includes(gone), gone);
});

test('logExcerpt is bounded, opens three windows for a repeated message, and falls back to the tail', () => {
  const repeated = Array.from({ length: 40 }, (_, i) => `error: could not lock config file .git/modules/m${i}/config`).join('\n');
  assert.equal(logExcerpt(repeated), Array.from({ length: 6 }, (_, i) => `error: could not lock config file .git/modules/m${i + 34}/config\n`).join(''));
  const huge = Array.from({ length: 20000 }, (_, i) => `error: failure number ${i} in a very long line`).join('\n');
  assert.ok(logExcerpt(huge).length <= 4000);
  const quiet = Array.from({ length: 100 }, (_, i) => `line ${i}`).join('\n');
  assert.equal(logExcerpt(quiet), Array.from({ length: 30 }, (_, i) => `line ${i + 70}\n`).join(''));
});

test('triageRequest asks a typed choice with instructions over a bounded state', () => {
  const files = Array.from({ length: 100 }, (_, i) => `source/slang/file-${i}.cpp`);
  const r = triageRequest({ check: 'test-slang', files, log: 'x\n'.repeat(1e6) });
  assert.deepEqual(Object.keys(r.questions), ['cause']);
  assert.equal(r.questions.cause.type, 'choice');
  assert.ok(r.questions.cause.instructions.length > 100);
  assert.deepEqual(Object.keys(r.questions.cause.criteria).sort(), ['caused_by_pr', 'flaky', 'on_base']);
  assert.match(r.state, /^Failing check: test-slang\n\nFiles the pull request changes \(first 60 of 100\):\nsource/);
  assert.ok(!r.state.includes('file-60.cpp'));
  assert.ok(r.state.length < 8000);
});

test('startTriageShadow starts nothing when decisions are off or decide.sh is missing', () => {
  const off = fakeDecide('off');
  assert.equal(startTriageShadow([{ number: 1, name: 'b', id: 1 }], off.script), null);
  assert.equal(startTriageShadow([{ number: 1, name: 'b', id: 1 }], path.join(off.dir, 'missing.sh')), null);
  assert.equal(startTriageShadow([], fakeDecide('shadow').script), null);
  assert.deepEqual(off.calls(), []);
});

test('startTriageShadow returns at once and leaves the triage to a detached child', () => {
  const on = fakeDecide('shadow');
  const t0 = Date.now();
  const pid = startTriageShadow([{ number: 1, name: 'b', id: 1 }], on.script);
  assert.ok(Date.now() - t0 < 2000, 'the gate does not wait for the triage');
  assert.ok(pid > 0);
  process.kill(-pid, 0); // the child leads its own process group, so the gate's group kill misses it
  process.kill(-pid, 'SIGKILL');
});

test('runTriage records one decision per target and skips a target it cannot read', async () => {
  const on = fakeDecide('shadow');
  let fileFetches = 0;
  const deps = {
    decide: on.script,
    files: async () => { fileFetches++; return ['source/slang/a.cpp']; },
    logTail: async (id) => {
      if (id === 3) throw new Error('GitHub API 502');
      return id === 4 ? null : `FAILED test: 'tests/t${id}.slang'`;
    },
  };
  await runTriage([1, 2, 3, 4].map((id) => ({ number: 12, name: 'job-' + id, id })), deps);
  assert.equal(fileFetches, 1, 'one changed-file fetch per PR');
  assert.deepEqual(on.calls(), [
    'ci-triage unexplained shader-slang/slang#12 job-1 job 1',
    'ci-triage unexplained shader-slang/slang#12 job-2 job 2',
  ]);
  const first = JSON.parse(fs.readFileSync(on.dir + '/stdin', 'utf8').split('\n')[0]);
  assert.match(first.state, /source\/slang\/a\.cpp[\s\S]*FAILED test: 'tests\/t1\.slang'/);
  assert.equal(first.questions.cause.type, 'choice');
});
