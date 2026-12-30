import fs from 'node:fs';
import path from 'node:path';

const RUBRIC_DIMS = [
  'conciseness',
  'no_filler_preamble',
  'gap_only_invitation',
  'evidence_honesty',
  'heritage_weighting_accuracy',
  'bilingual_quality',
];

function sanitizeText(str) {
  return String(str || '')
    .replace(/ft_session=[^;\s"']+/gi, 'ft_session=[REDACTED]')
    .replace(/Bearer\s+[A-Za-z0-9._-]+/gi, 'Bearer [REDACTED]')
    .replace(/(THE_GRID_AI_API_KEY|AI_API_KEY|AI_JUDGE_KEY|SESSION_SECRET)\s*=\s*\S+/gi, '$1=[REDACTED]');
}

function sanitizeValue(val) {
  if (typeof val === 'string') return sanitizeText(val);
  if (Array.isArray(val)) return val.map(sanitizeValue);
  if (val && typeof val === 'object') {
    const out = {};
    for (const [k, v] of Object.entries(val)) {
      if (/^(cookie|token|secret|apiKey|authorization|env)$/i.test(k)) continue;
      out[k] = sanitizeValue(v);
    }
    return out;
  }
  return val;
}

function pct(num, den) {
  if (!den) return null;
  return Math.round((num / den) * 1000) / 10;
}

function avgScoresFor(items) {
  const sums = {};
  const counts = {};
  for (const d of RUBRIC_DIMS) {
    sums[d] = 0;
    counts[d] = 0;
  }
  for (const r of items) {
    const scores = r?.judge?.scores;
    if (!scores || r?.judge?.skipped) continue;
    for (const d of RUBRIC_DIMS) {
      if (typeof scores[d] === 'number' && Number.isFinite(scores[d])) {
        sums[d] += scores[d];
        counts[d]++;
      }
    }
  }
  const out = {};
  for (const d of RUBRIC_DIMS) {
    out[d] = counts[d] ? Math.round((sums[d] / counts[d]) * 100) / 100 : null;
  }
  return out;
}

function collectFailureModes(items) {
  const map = new Map();
  const add = (kind, msg, caseId) => {
    const clean = sanitizeText(msg).slice(0, 180);
    const key = `${kind}: ${clean}`;
    let entry = map.get(key);
    if (!entry) {
      entry = { kind, message: clean, count: 0, caseIds: [] };
      map.set(key, entry);
    }
    entry.count++;
    if (!entry.caseIds.includes(caseId)) entry.caseIds.push(caseId);
  };
  for (const r of items) {
    if (r.skipped) continue;
    for (const f of r.det?.failures || []) add('deterministic', f, r.id);
    for (const b of r.browser?.results || []) {
      for (const f of b.failures || []) add('browser', f, r.id);
    }
    for (const f of r.judge?.failures || []) add('judge', f, r.id);
  }
  return [...map.values()].sort((a, b) => b.count - a.count || a.kind.localeCompare(b.kind));
}

export function buildReport({ suiteName, meta = {}, results = [] }) {
  const sanitizedMeta = sanitizeValue(meta);
  const cases = results.map((r) => sanitizeValue(r));
  const executed = cases.filter((c) => !c.skipped);

  const total = executed.length;
  const passed = executed.filter((c) => c.ok).length;
  const failed = total - passed;

  const detRun = executed.filter((c) => c.det && !c.det.skipped).length;
  const detPassed = executed.filter((c) => c.det && !c.det.skipped && c.det.ok).length;

  const browserCases = executed.filter((c) => c.browser && !c.browser.skipped);
  const browserRun = browserCases.length;
  const browserPassed = browserCases.filter((c) => c.browser.ok).length;

  const judgeCases = executed.filter((c) => c.judge && !c.judge.skipped);
  const judgeRun = judgeCases.length;
  const judgePassed = judgeCases.filter((c) => c.judge.ok).length;

  const summary = {
    totalCasesInSuite: cases.length,
    total,
    skipped: cases.length - total,
    passed,
    failed,
    overallPassRate: pct(passed, total),
    detRun,
    detPassed,
    detPassRate: pct(detPassed, detRun),
    browserRun,
    browserPassed,
    browserPassRate: pct(browserPassed, browserRun),
    judgeRun,
    judgePassed,
    judgePassRate: pct(judgePassed, judgeRun),
    avgJudgeScores: avgScoresFor(executed),
    failureModes: collectFailureModes(executed),
  };

  const dimGroups = new Map();
  for (const c of executed) {
    const dim = c.dimension || 'uncategorized';
    if (!dimGroups.has(dim)) dimGroups.set(dim, []);
    dimGroups.get(dim).push(c);
  }

  const dimensions = {};
  for (const [dim, items] of dimGroups.entries()) {
    const dTotal = items.length;
    const dPassed = items.filter((x) => x.ok).length;
    const dDetPassed = items.filter((x) => x.det?.ok).length;
    const dBrItems = items.filter((x) => x.browser && !x.browser.skipped);
    const dBrPassed = dBrItems.filter((x) => x.browser.ok).length;
    const dJgItems = items.filter((x) => x.judge && !x.judge.skipped);
    const dJgPassed = dJgItems.filter((x) => x.judge.ok).length;

    dimensions[dim] = {
      total: dTotal,
      passed: dPassed,
      failed: dTotal - dPassed,
      passRate: pct(dPassed, dTotal),
      detPassed: dDetPassed,
      detPassRate: pct(dDetPassed, dTotal),
      browserRun: dBrItems.length,
      browserPassed: dBrPassed,
      browserPassRate: pct(dBrPassed, dBrItems.length),
      judgeRun: dJgItems.length,
      judgePassed: dJgPassed,
      judgePassRate: pct(dJgPassed, dJgItems.length),
      avgJudgeScores: avgScoresFor(items),
      failureModes: collectFailureModes(items),
    };
  }

  return {
    suiteName: sanitizeText(suiteName || 'Tory Evaluation Suite'),
    generatedAt: new Date().toISOString(),
    meta: sanitizedMeta,
    summary,
    dimensions,
    cases,
  };
}

function fmtRate(rate, passed, total) {
  if (!total) return 'N/A';
  return `${passed}/${total} (${rate}%)`;
}

export function renderMarkdownReport(reportObj) {
  const s = reportObj.summary || {};
  const lines = [];
  lines.push(`# ${reportObj.suiteName || 'Tory Evaluation Report'}`);
  lines.push('');
  lines.push(`- **Generated**: ${reportObj.generatedAt}`);
  if (reportObj.meta?.mode) lines.push(`- **Mode**: ${reportObj.meta.mode}`);
  if (reportObj.meta?.judgeMode) lines.push(`- **Judge Mode**: ${reportObj.meta.judgeMode}`);
  if (typeof reportObj.meta?.liveRequestsUsed === 'number') {
    lines.push(
      `- **Live \`/api/ask\` requests**: ${reportObj.meta.liveRequestsUsed}${
        reportObj.meta.maxLiveRequests != null ? ` / ${reportObj.meta.maxLiveRequests} cap` : ''
      }`
    );
  }
  lines.push('');

  lines.push('## Summary');
  lines.push('');
  lines.push(`| Metric | Result |`);
  lines.push(`|---|---|`);
  lines.push(`| Overall Pass Rate | ${fmtRate(s.overallPassRate, s.passed, s.total)} |`);
  lines.push(`| Deterministic Assertions | ${fmtRate(s.detPassRate, s.detPassed, s.detRun)} |`);
  lines.push(`| Browser UI Checks | ${fmtRate(s.browserPassRate, s.browserPassed, s.browserRun)} |`);
  lines.push(`| Automated LLM Judge | ${fmtRate(s.judgePassRate, s.judgePassed, s.judgeRun)} |`);
  if (s.skipped) lines.push(`| Skipped (budget/filter) | ${s.skipped} |`);
  lines.push('');

  if (s.judgeRun > 0) {
    lines.push('### Judge Average Scores (1–5)');
    lines.push('');
    lines.push('| Dimension | Avg Score |');
    lines.push('|---|---|');
    for (const d of RUBRIC_DIMS) {
      const val = s.avgJudgeScores?.[d];
      lines.push(`| \`${d}\` | ${val == null ? 'N/A' : `${val} / 5`} |`);
    }
    lines.push('');
  }

  lines.push('## Quality Dimension Breakdown');
  lines.push('');
  lines.push('| Dimension | Overall | Deterministic | Browser UI | Judge |');
  lines.push('|---|---|---|---|---|');
  for (const [dim, d] of Object.entries(reportObj.dimensions || {})) {
    lines.push(
      `| \`${dim}\` | ${fmtRate(d.passRate, d.passed, d.total)} | ${fmtRate(d.detPassRate, d.detPassed, d.total)} | ${fmtRate(d.browserPassRate, d.browserPassed, d.browserRun)} | ${fmtRate(d.judgePassRate, d.judgePassed, d.judgeRun)} |`
    );
  }
  lines.push('');

  if ((s.failureModes || []).length) {
    lines.push('## Surfaced Failure Modes');
    lines.push('');
    for (const fm of s.failureModes) {
      lines.push(`- **[${fm.kind}]** (${fm.count}x, cases: ${fm.caseIds.map((id) => `\`${id}\``).join(', ')}): ${fm.message}`);
    }
    lines.push('');
  }

  lines.push('## Per-Case Results');
  lines.push('');
  lines.push('| Case ID | Dimension | Lang | Overall | Det | Browser | Judge | Notes |');
  lines.push('|---|---|---|---|---|---|---|---|');
  for (const c of reportObj.cases || []) {
    if (c.skipped) {
      lines.push(`| \`${c.id}\` | \`${c.dimension || '-'}\` | ${c.lang || 'en'} | SKIPPED | - | - | - | ${c.skipReason || 'Skipped'} |`);
      continue;
    }
    const overallStr = c.ok ? 'PASS' : 'FAIL';
    const detStr = c.det?.ok ? 'PASS' : `FAIL (${c.det?.failures?.length || 0})`;
    const brStr = !c.browser || c.browser.skipped ? 'SKIP' : (c.browser.ok ? 'PASS' : 'FAIL');
    const jgStr = !c.judge || c.judge.skipped ? 'SKIP' : (c.judge.ok ? 'PASS' : 'FAIL');
    const noteParts = [
      ...(c.det?.failures || []),
      ...((c.browser?.results || []).flatMap((b) => b.failures || [])),
      ...(c.judge?.failures || []),
    ];
    const note = noteParts.length ? noteParts.slice(0, 2).join('; ').replace(/\|/g, '\\|') : (c.judge?.rationale || '').replace(/\|/g, '\\|');
    lines.push(`| \`${c.id}\` | \`${c.dimension || '-'}\` | ${c.lang || 'en'} | ${overallStr} | ${detStr} | ${brStr} | ${jgStr} | ${note.slice(0, 140)} |`);
  }
  lines.push('');

  const failedCases = (reportObj.cases || []).filter((c) => !c.skipped && (!c.ok || (c.warnings || []).length));
  if (failedCases.length) {
    lines.push('## Detailed Failure & Warning Notes');
    lines.push('');
    for (const c of failedCases) {
      lines.push(`### \`${c.id}\` (${c.title || c.dimension || ''})`);
      if (c.det?.failures?.length) {
        lines.push('- **Deterministic failures**:');
        for (const f of c.det.failures) lines.push(`  - ${f}`);
      }
      const brFails = (c.browser?.results || []).flatMap((b) =>
        (b.failures || []).map((f) => `[viewport ${b.viewport}] ${f}`)
      );
      if (brFails.length) {
        lines.push('- **Browser UI failures**:');
        for (const f of brFails) lines.push(`  - ${f}`);
      }
      if (c.judge && !c.judge.skipped && (!c.judge.ok || c.judge.failures?.length)) {
        lines.push(`- **Judge** (pass=${c.judge.pass}, scores=${JSON.stringify(c.judge.scores)}):`);
        for (const f of c.judge.failures || []) lines.push(`  - ${f}`);
        if (c.judge.rationale) lines.push(`  - Rationale: ${c.judge.rationale}`);
      }
      if (c.warnings?.length) {
        lines.push('- **Warnings**:');
        for (const w of c.warnings) lines.push(`  - ${w}`);
      }
      lines.push('');
    }
  }

  return sanitizeText(lines.join('\n'));
}

export function writeReports(reportObj, outDir) {
  const dir = path.resolve(outDir);
  fs.mkdirSync(dir, { recursive: true });
  const jsonPath = path.join(dir, 'report.json');
  const mdPath = path.join(dir, 'report.md');
  const safeJson = sanitizeText(JSON.stringify(reportObj, null, 2));
  const safeMd = renderMarkdownReport(reportObj);
  fs.writeFileSync(jsonPath, safeJson, 'utf8');
  fs.writeFileSync(mdPath, safeMd, 'utf8');
  return { jsonPath, mdPath };
}
