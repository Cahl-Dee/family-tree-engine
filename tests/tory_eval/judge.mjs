const THE_GRID_URL = 'https://api.thegrid.ai/v1/chat/completions';

const RUBRIC_DIMENSIONS = [
  'conciseness',
  'no_filler_preamble',
  'gap_only_invitation',
  'evidence_honesty',
  'heritage_weighting_accuracy',
  'bilingual_quality',
];

function normalizeCompletionsUrl(rawUrl) {
  const base = String(rawUrl || '').trim().replace(/\/+$/, '');
  if (!/^https?:\/\//i.test(base)) return null;
  return base.endsWith('/chat/completions') ? base : `${base}/chat/completions`;
}

export function resolveJudgeConfig(env = process.env) {
  const e = env || {};
  const judgeUrl = normalizeCompletionsUrl(e.AI_JUDGE_URL || e.AI_JUDGE_BASE_URL);
  const judgeKey = String(e.AI_JUDGE_KEY || e.AI_JUDGE_API_KEY || '').trim();
  const judgeModel = String(e.AI_JUDGE_MODEL || '').trim();
  if (judgeUrl && judgeKey && judgeModel) {
    return { url: judgeUrl, token: judgeKey, model: judgeModel };
  }

  const gridKey = String(e.THE_GRID_AI_API_KEY || '').trim();
  if (gridKey) {
    return {
      url: THE_GRID_URL,
      token: gridKey,
      model: String(e.AI_JUDGE_MODEL || e.THE_GRID_AI_MODEL || 'text-prime').trim() || 'text-prime',
    };
  }

  const aiUrl = normalizeCompletionsUrl(e.AI_BASE_URL);
  const aiKey = String(e.AI_API_KEY || '').trim();
  const aiModel = String(e.AI_MODEL || '').trim();
  if (aiUrl && aiKey && aiModel) {
    return { url: aiUrl, token: aiKey, model: aiModel };
  }

  return null;
}

export function parseJudgeJson(rawContent) {
  let s = String(rawContent || '').trim();
  // Strip markdown code fences if present
  const fenceMatch = s.match(/```(?:json)?\s*([\s\S]*?)\s*```/i);
  if (fenceMatch) {
    s = fenceMatch[1].trim();
  }

  let parsed;
  try {
    parsed = JSON.parse(s);
  } catch {
    const start = s.indexOf('{');
    const end = s.lastIndexOf('}');
    if (start >= 0 && end > start) {
      parsed = JSON.parse(s.slice(start, end + 1));
    } else {
      throw new Error('Judge response was not valid JSON');
    }
  }

  const rawScores = parsed && typeof parsed.scores === 'object' && parsed.scores ? parsed.scores : {};
  const scores = {};
  const warnings = [];
  const lowScoreFailures = [];

  for (const dim of RUBRIC_DIMENSIONS) {
    const val = rawScores[dim];
    if (val === null || val === undefined || val === 'N/A' || val === 'na') {
      scores[dim] = null;
      continue;
    }
    const num = Number(val);
    if (!Number.isFinite(num)) {
      scores[dim] = null;
      continue;
    }
    const clamped = Math.max(1, Math.min(5, Math.round(num)));
    scores[dim] = clamped;
    if (clamped <= 2) {
      lowScoreFailures.push(`Judge rubric "${dim}" scored ${clamped}/5`);
    } else if (clamped === 3) {
      warnings.push(`Judge rubric "${dim}" scored 3/5 (marginal)`);
    }
  }

  const reportedFailures = Array.isArray(parsed?.failures)
    ? parsed.failures.map((f) => String(f || '').trim()).filter(Boolean)
    : [];

  const allGe4 = RUBRIC_DIMENSIONS.every((d) => scores[d] === null || scores[d] >= 4);
  const rawPass = typeof parsed?.pass === 'boolean' ? parsed.pass : allGe4;
  const pass = Boolean(rawPass && allGe4);

  const failures = [...reportedFailures];
  for (const lsf of lowScoreFailures) {
    if (!failures.some((f) => f.includes(lsf))) failures.push(lsf);
  }
  if (!pass && !failures.length) {
    const sub4 = RUBRIC_DIMENSIONS.filter((d) => scores[d] !== null && scores[d] < 4)
      .map((d) => `${d}=${scores[d]}/5`);
    failures.push(sub4.length ? `Judge pass threshold not met (${sub4.join(', ')})` : 'Judge marked case as failed');
  }

  const rationale = String(parsed?.rationale || '').trim();
  return { scores, failures, warnings, rationale, pass };
}

function buildJudgePrompt({ caseDef, sseParsed }) {
  const jc = caseDef?.judge_context || {};
  const cardSummary = (sseParsed?.cards || []).map((c) => {
    if (c?.type === 'photos') return { type: 'photos', ids: c.ids, compact: c.compact };
    if (c?.type === 'map') {
      const places = Array.isArray(c.places)
        ? c.places.map((p) =>
            p && p.privacy_scope === 'state'
              ? { ...p, note: '(state-level centroid for living-person privacy)' }
              : p
          )
        : c.places;
      return { type: 'map', mode: c.mode || 'migrations', title: c.title, places, migrations: c.migrations };
    }
    if (c?.type === 'doc') return { type: 'doc', doc_key: c.doc_key, title: c.title, archive: c.archive };
    if (c?.type === 'people') return { type: 'people', ids: (c.items || []).map((x) => x.id || x) };
    return c;
  });

  const payload = {
    case_id: caseDef?.id || '',
    dimension: caseDef?.dimension || '',
    requested_language: caseDef?.lang || 'en',
    user_prompt: caseDef?.prompt || '',
    ...(Array.isArray(caseDef?.turns_transcript) && caseDef.turns_transcript.length > 1
      ? { conversation_history: caseDef.turns_transcript }
      : {}),
    record_density: jc.record_density || 'unspecified',
    expected_facts: jc.expected_facts || [],
    rubric_focus: jc.rubric_focus || RUBRIC_DIMENSIONS,
    tory_response: {
      prose: sseParsed?.text || '',
      tool_labels: [...(sseParsed?.toolStarts || []), ...(sseParsed?.toolDones || [])].map((t) => t.label).filter(Boolean),
      cards: cardSummary,
      sources_count: (sseParsed?.sources || []).length,
      source_titles: (sseParsed?.sources || []).map((s) => s?.title).filter(Boolean),
      followups: sseParsed?.followups || [],
    },
  };

  return [
    'Evaluate the following Tory family-historian assistant response strictly against the 6 rubric dimensions (1 to 5, or null if truly not applicable):',
    '1. conciseness: Focused, scannable, directly answers the question without bloat (2-4 sentences for portrait/photo questions).',
    '2. no_filler_preamble: Does NOT open with "I\'ll look that up", "Let me check", "Voy a buscar", etc.',
    '3. gap_only_invitation: Invites the user to send photos/documents/memories ONLY when record_density is sparse or exhausted_online; NEVER invites contributions when well_documented, privacy_only, small_talk, or involving under-13 children.',
    '4. evidence_honesty: Distinguishes confirmed records from probable/inferred/unverified/exhausted_online/missing; never fabricates places or events.',
    '5. heritage_weighting_accuracy: If heritage/ancestry composition was asked, uses generation-weighted (1/2^g) proportions and notes paper-trail vs DNA; otherwise null.',
    '6. bilingual_quality: Natural idiomatic prose in requested_language ("en" or "es") without untranslated leakage.',
    '',
    'Return ONLY raw JSON (no markdown fences) in this exact shape:',
    '{"scores":{"conciseness":5,"no_filler_preamble":5,"gap_only_invitation":5,"evidence_honesty":5,"heritage_weighting_accuracy":null,"bilingual_quality":5},"pass":true,"failures":[],"rationale":"Brief 1-2 sentence explanation."}',
    '',
    'Input to evaluate:',
    JSON.stringify(payload, null, 2),
  ].join('\n');
}

function extractMessageContent(msg) {
  const c = msg?.content;
  if (typeof c === 'string') return c;
  if (Array.isArray(c)) {
    return c
      .map((part) => {
        if (typeof part === 'string') return part;
        if (part && typeof part === 'object' && typeof part.text === 'string') return part.text;
        return '';
      })
      .join('');
  }
  return '';
}

function redactSecret(str, token) {
  let out = String(str || '').replace(/\bBearer\s+\S+/gi, 'Bearer [REDACTED]');
  if (token) {
    out = out.split(token).join('[REDACTED]');
  }
  return out;
}

export async function judgeCase({ caseDef, sseParsed, config, fetchImpl = globalThis.fetch }) {
  if (!config || !config.url || !config.token || !config.model) {
    return {
      skipped: true,
      ok: true,
      scores: {},
      failures: [],
      warnings: [],
      rationale: 'Judge skipped (no provider configured)',
      pass: true,
    };
  }

  const messages = [
    {
      role: 'system',
      content:
        'You are a strict, independent quality evaluator for a genealogy assistant. Respond with valid JSON only.',
    },
    { role: 'user', content: buildJudgePrompt({ caseDef, sseParsed }) },
  ];

  const timeoutMs = Number(config.timeoutMs) > 0 ? Number(config.timeoutMs) : 60000;
  const retryBackoffMs = Number.isFinite(Number(config.retryBackoffMs)) ? Math.max(0, Number(config.retryBackoffMs)) : 750;
  const isTransientError = (err) => {
    if (!err) return false;
    if (err.name === 'AbortError') return true;
    const status = Number(err.status);
    if (status === 429 || status >= 500) return true;
    return /abort|timed?\s*out|econnreset|etimedout|eai_again|socket|network|fetch failed/i.test(String(err.message || ''));
  };

  const requestOnce = async (useResponseFormat) => {
    const attemptFetch = async () => {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), timeoutMs);
      try {
        const body = {
          model: config.model,
          temperature: 0,
          reasoning_effort: 'low',
          max_tokens: 4096,
          messages,
        };
        if (useResponseFormat) {
          body.response_format = { type: 'json_object' };
        }
        const resp = await fetchImpl(config.url, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${config.token}`,
          },
          body: JSON.stringify(body),
          signal: ctrl.signal,
        });

        if (!resp.ok) {
          const rawErrBody = await resp.text().catch(() => '');
          const safeErrBody = redactSecret(rawErrBody, config.token);
          if (useResponseFormat && resp.status === 400 && /response_format|json_object/i.test(safeErrBody)) {
            return { unsupportedFormat: true };
          }
          const httpErr = new Error(`Judge HTTP ${resp.status}${safeErrBody ? `: ${safeErrBody.slice(0, 160)}` : ''}`);
          httpErr.status = resp.status;
          throw httpErr;
        }

        return { data: await resp.json(), unsupportedFormat: false };
      } finally {
        clearTimeout(timer);
      }
    };

    try {
      return await attemptFetch();
    } catch (err) {
      if (!isTransientError(err)) throw err;
      if (retryBackoffMs > 0) {
        await new Promise((resolve) => setTimeout(resolve, retryBackoffMs));
      }
      return await attemptFetch();
    }
  };

  try {
    let useResponseFormat = true;
    let lastParseErr = null;

    for (let attempt = 0; attempt < 2; attempt++) {
      let res = await requestOnce(useResponseFormat);
      if (res.unsupportedFormat) {
        useResponseFormat = false;
        res = await requestOnce(false);
      }

      const rawContent = extractMessageContent(res.data?.choices?.[0]?.message);
      if (!rawContent.trim()) {
        lastParseErr = new Error('Judge returned empty content');
        continue;
      }
      try {
        const parsed = parseJudgeJson(rawContent);
        return {
          skipped: false,
          ok: parsed.pass,
          scores: parsed.scores,
          failures: parsed.failures,
          warnings: parsed.warnings,
          rationale: parsed.rationale,
          pass: parsed.pass,
        };
      } catch (parseErr) {
        lastParseErr = parseErr;
      }
    }

    throw lastParseErr || new Error('Judge response was not valid JSON');
  } catch (err) {
    // Never include auth token or request headers in error strings
    const msg = redactSecret(err?.message || err || 'Judge call failed', config.token).slice(0, 240);
    return {
      skipped: false,
      ok: false,
      scores: {},
      failures: [`Judge evaluation error: ${msg}`],
      warnings: [],
      rationale: '',
      pass: false,
    };
  }
}
