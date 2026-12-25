const { SESSION_COOKIE, parseAllowed, parseCookies, verifySession, readJson } = require('./_auth');
const tree = require('./_tree');
const PRIVACY = require('./_privacy.json');
let SITE = {};
try {
  SITE = require('./_config.json');
} catch {}

const GATEWAY_URL = 'https://ai-gateway.vercel.sh/v1/chat/completions';
const DEFAULT_MODEL = 'google/gemini-4-neon';

const TOOLS = [
  {
    type: 'function',
    function: {
      name: 'search_people',
      description: 'Search people in the family tree by name, alias, birthplace, country, notes, or birth year range.',
      parameters: {
        type: 'object',
        properties: {
          query: { type: 'string', description: 'Name, surname, keyword, or note text to search for.' },
          place: { type: 'string', description: 'Optional town, region, or country filter.' },
          born_from: { type: 'integer', description: 'Optional minimum birth year.' },
          born_to: { type: 'integer', description: 'Optional maximum birth year.' },
          limit: { type: 'integer', description: 'Max results (default 15, max 30).' },
        },
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'get_person',
      description: 'Get full privacy-safe details for a specific person: dates, birthplace, parents, spouses, siblings, children, life events, notes, and cited sources.',
      parameters: {
        type: 'object',
        properties: {
          id: { type: 'string', description: 'Person ID or full name.' },
        },
        required: ['id'],
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'get_relationship',
      description: 'Find how two people are related and the shortest family path connecting them.',
      parameters: {
        type: 'object',
        properties: {
          person_a: { type: 'string', description: 'First person ID or name.' },
          person_b: { type: 'string', description: 'Second person ID or name.' },
        },
        required: ['person_a', 'person_b'],
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'get_ancestors',
      description: 'List ancestors of a person, optionally filtered by country, town, or confirmed records only, along with country and town counts.',
      parameters: {
        type: 'object',
        properties: {
          id: { type: 'string', description: 'Person ID or name (defaults to the active viewer).' },
          max_generations: { type: 'integer', description: 'How many generations up to walk (default 8).' },
          country: { type: 'string', description: 'Optional country name filter (e.g. Italy, Germany, United States).' },
          town: { type: 'string', description: 'Optional town name filter.' },
          confirmed_only: { type: 'boolean', description: 'If true, only follow confirmed record links.' },
          limit: { type: 'integer', description: 'Max ancestors to return (default 30).' },
        },
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'get_descendants',
      description: 'List children, grandchildren, and descendants of a person.',
      parameters: {
        type: 'object',
        properties: {
          id: { type: 'string', description: 'Person ID or name.' },
          max_generations: { type: 'integer', description: 'How many generations down (default 4).' },
        },
        required: ['id'],
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'get_stats',
      description: 'Get high-level summary stats for a person: ancestor counts, countries, top towns, oldest verified ancestor, oldest photo, longevity record, and immigrant arrivals.',
      parameters: {
        type: 'object',
        properties: {
          id: { type: 'string', description: 'Person ID or name (defaults to the active viewer).' },
        },
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'search_sources',
      description: 'Search cited historical records, certificates, manifests, and memorials in the tree.',
      parameters: {
        type: 'object',
        properties: {
          query: { type: 'string', description: 'Keywords to match in source titles, URLs, or linked people.' },
          limit: { type: 'integer', description: 'Max results (default 12).' },
        },
        required: ['query'],
      },
    },
  },
];

function runTool(name, args, viewer) {
  const a = args && typeof args === 'object' ? args : {};
  switch (name) {
    case 'search_people': return tree.searchPeople(a, viewer);
    case 'get_person': return tree.getPerson(a, viewer);
    case 'get_relationship': return tree.getRelationship(a);
    case 'get_ancestors': return tree.getAncestors(a, viewer);
    case 'get_descendants': return tree.getDescendants(a, viewer);
    case 'get_stats': return tree.getStats(a, viewer);
    case 'search_sources': return tree.searchSources(a, viewer);
    default: return { error: `Unknown tool: ${name}` };
  }
}

function toolLabel(name, args, viewerName, lang) {
  const es = lang === 'es';
  const a = args || {};
  const who = a.id ? tree.cleanName(tree.resolveId(a.id)) || a.id : viewerName;
  switch (name) {
    case 'get_stats':
      return es ? `Consultando el resumen de ${who}` : `Checking ${who}'s family summary`;
    case 'search_people': {
      const q = [a.query, a.place].filter(Boolean).join(' · ');
      return es ? `Buscando familiares${q ? `: «${q}»` : ''}` : `Searching relatives${q ? `: “${q}”` : ''}`;
    }
    case 'get_person':
      return es ? `Leyendo el perfil de ${who}` : `Reading ${who}'s record`;
    case 'get_relationship':
      return es ? 'Trazando el parentesco' : 'Tracing how they connect';
    case 'get_ancestors': {
      const f = [a.confirmed_only ? (es ? 'confirmados' : 'verified') : '', a.town || a.country || ''].filter(Boolean).join(', ');
      return es
        ? `Revisando antepasados de ${who}${f ? ` (${f})` : ''}`
        : `Checking ${who}'s ancestors${f ? ` (${f})` : ''}`;
    }
    case 'get_descendants':
      return es ? `Buscando descendientes de ${who}` : `Checking descendants of ${who}`;
    case 'search_sources':
      return es ? `Buscando fuentes: «${a.query || ''}»` : `Checking records: “${a.query || ''}”`;
    default:
      return es ? 'Consultando el árbol' : 'Checking the family tree';
  }
}

function toolSummary(name, res, lang) {
  const es = lang === 'es';
  if (!res || res.error) return es ? 'Sin datos' : 'No match';
  switch (name) {
    case 'get_stats': {
      const c = res.ancestors_in_line || 0;
      const cos = (res.countries || []).length;
      return es ? `${c} antepasados · ${cos} países` : `${c} ancestors · ${cos} countries`;
    }
    case 'search_people':
      return es ? `${res.total_matches} coincidencias` : `${res.total_matches} matches`;
    case 'get_person': {
      const s = (res.sources || []).length;
      return es
        ? (s ? `${s} fuente${s === 1 ? '' : 's'}` : 'Registro leído')
        : (s ? `${s} source${s === 1 ? '' : 's'}` : 'Record read');
    }
    case 'get_relationship':
      return res.b_relative_to_a || (es ? 'Conexión encontrada' : 'Connected');
    case 'get_ancestors':
      return es ? `${res.total_matching_ancestors} antepasados` : `${res.total_matching_ancestors} ancestors`;
    case 'get_descendants':
      return es ? `${res.total_descendants} descendientes` : `${res.total_descendants} descendants`;
    case 'search_sources':
      return es ? `${res.total_matches} fuentes` : `${res.total_matches} sources`;
    default:
      return es ? 'Listo' : 'Done';
  }
}

async function streamGatewayCall(token, payload, onThinking, onDelta) {
  const resp = await fetch(GATEWAY_URL, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ ...payload, stream: true }),
  });

  if (!resp.ok) {
    const data = await resp.json().catch(() => ({}));
    throw new Error(data?.error?.message || data?.message || `AI Gateway error (${resp.status})`);
  }

  const ct = resp.headers.get('content-type') || '';
  if (!ct.includes('text/event-stream') || !resp.body) {
    const data = await resp.json().catch(() => ({}));
    const msg = data?.choices?.[0]?.message || {};
    const txt = typeof msg.content === 'string' ? msg.content : '';
    if (txt) onDelta(txt);
    return {
      message: msg,
      text: txt,
      toolCalls: Array.isArray(msg.tool_calls) ? msg.tool_calls : [],
    };
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buf = '';
  let content = '';
  let reasoning = '';
  const tcMap = new Map();

  const processLine = (line) => {
    const trimmed = line.trim();
    if (!trimmed.startsWith('data:')) return;
    const raw = trimmed.slice(5).trim();
    if (!raw || raw === '[DONE]') return;
    let obj;
    try {
      obj = JSON.parse(raw);
    } catch {
      return;
    }
    const delta = obj?.choices?.[0]?.delta;
    if (!delta) return;

    const rText =
      typeof delta.reasoning_content === 'string'
        ? delta.reasoning_content
        : typeof delta.reasoning === 'string'
        ? delta.reasoning
        : '';
    if (rText) {
      reasoning += rText;
      onThinking(rText);
    }

    if (typeof delta.content === 'string' && delta.content) {
      content += delta.content;
      onDelta(delta.content);
    }

    if (Array.isArray(delta.tool_calls)) {
      for (const tc of delta.tool_calls) {
        const idx = tc.index ?? 0;
        let entry = tcMap.get(idx);
        if (!entry) {
          entry = { id: '', type: 'function', function: { name: '', arguments: '' } };
          tcMap.set(idx, entry);
        }
        if (tc.id) entry.id = tc.id;
        if (tc.type) entry.type = tc.type;
        if (tc.function?.name) entry.function.name += tc.function.name;
        if (tc.function?.arguments) entry.function.arguments += tc.function.arguments;
        // Preserve any provider-specific metadata (e.g., Gemini thought_signature / extra_content)
        for (const [k, v] of Object.entries(tc)) {
          if (k !== 'index' && k !== 'id' && k !== 'type' && k !== 'function' && v !== undefined) {
            entry[k] = v;
          }
        }
      }
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    let nl;
    while ((nl = buf.indexOf('\n')) >= 0) {
      processLine(buf.slice(0, nl));
      buf = buf.slice(nl + 1);
    }
  }
  if (buf.trim()) processLine(buf);

  const toolCalls = [...tcMap.entries()].sort((a, b) => a[0] - b[0]).map(([, v]) => v);
  const message = { role: 'assistant', content: content || null };
  if (reasoning) message.reasoning_content = reasoning;
  if (toolCalls.length) message.tool_calls = toolCalls;
  return { message, text: content.trim(), toolCalls };
}

module.exports = async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'POST') {
    res.status(405).json({ error: 'Method not allowed' });
    return;
  }

  // Defense-in-depth auth check when site auth is enabled (fail closed if half-configured)
  const secret = process.env.SESSION_SECRET;
  const allowedRaw = process.env.ALLOWED_EMAILS;
  const hasSecret = Boolean(secret && secret.trim());
  const hasAllowed = Boolean(allowedRaw && allowedRaw.trim());
  if (hasSecret !== hasAllowed) {
    res.status(503).json({ error: 'Authentication is misconfigured.' });
    return;
  }
  // Never answer strangers: this endpoint spends the site owner's AI credits, so it needs sign-in even on a public site.
  if (!hasSecret && !hasAllowed) {
    res.status(403).json({ error: 'Ask is only available on sites with sign-in turned on.' });
    return;
  }
  {
    const allowed = parseAllowed(allowedRaw);
    const cookies = parseCookies(req.headers.cookie);
    const session = verifySession(cookies[SESSION_COOKIE], secret);
    const email = session && typeof session.email === 'string' ? session.email.trim().toLowerCase() : '';
    if (!session || !email || !allowed.has(email)) {
      res.status(401).json({ error: 'Please sign in to ask questions.' });
      return;
    }
  }

  const token =
    process.env.AI_GATEWAY_API_KEY ||
    (process.env.VERCEL ? req.headers['x-vercel-oidc-token'] : null) ||
    process.env.VERCEL_OIDC_TOKEN;

  if (!token) {
    res.status(503).json({
      error:
        'AI assistant is not configured yet.',
    });
    return;
  }

  let body;
  try {
    body = await readJson(req, 64 * 1024);
  } catch (err) {
    res.status(err.statusCode || 400).json({ error: 'Invalid request body.' });
    return;
  }
  const rawMsgs = Array.isArray(body.messages) ? body.messages : [];
  if (!rawMsgs.length) {
    res.status(400).json({ error: 'No message provided.' });
    return;
  }

  const defaultRoot = tree.DEFAULT_ROOT || '';
  const viewerId = tree.resolveId(body.me) || defaultRoot;
  const viewerName = tree.cleanName(viewerId) || 'the viewer';
  const lang = body.lang === 'es' ? 'es' : 'en';
  const familyName = SITE.family_name || SITE.title || 'family tree';
  const adminName = SITE.admin_name || 'the site administrator';

  const focusId = body.focus ? tree.resolveId(body.focus) : null;

  // Switch to Server-Sent Events for live progress + token streaming
  res.writeHead(200, {
    'Content-Type': 'text/event-stream; charset=utf-8',
    'Cache-Control': 'no-cache, no-store, no-transform',
    Connection: 'keep-alive',
    'X-Accel-Buffering': 'no',
  });
  const send = (ev) => res.write(`data: ${JSON.stringify(ev)}\n\n`);

  const privacy = PRIVACY[lang];
  const privacyText = [privacy.intro, ...privacy.sections.map((s) => `${s.h}: ${s.items.join(' ')}`)].join('\n');

  const systemText = [
    `You are a warm, knowledgeable Family Historian for the ${familyName}.`,
    `The user is currently viewing the tree as: ${viewerName} (id: "${viewerId}").`,
    `Frame relationships relative to ${viewerName} unless the user asks about someone else.`,
    `Language: Reply in ${lang === 'es' ? 'Spanish' : 'English'} (or match whichever language the user writes in).`,
    `Rules:`,
    `- ALWAYS use the provided tools to look up facts before answering. Never invent dates, places, names, or stories.`,
    `- Be efficient with tool calls: get_stats already includes documented_arrivals, countries, top_towns, oldest_confirmed_ancestor, oldest_photographed_ancestor, and longest_lived_ancestor in one call.`,
    `- Whenever you mention a specific person from the tree, format their name as [[id|Display Name]] (for example [[person_id|Jane Doe]]) so the app turns them into clickable profile chips. Do NOT wrap [[id|Name]] inside bold asterisks.`,
    `- Be honest about evidence quality: distinguish confirmed records from probable links or unchecked public-tree entries (especially anything before 1550).`,
    `- Use clean, readable Markdown: short paragraphs, bullet points, or clear subheadings (###) when listing multiple people.`,
    `- Respect living-person privacy: never guess or extrapolate private details for living people.`,
    `- The tree grows with help from family. When you answer about a particular person or branch, close with one short, friendly line inviting the user to send ${adminName} any photos, documents or stories they have, or to ask ${adminName} to research that branch further.`,
    `- Make that invitation clearer when get_person shows research.status other than "researched", when no record answers the question, or when the person asked about is not in the tree: say plainly that this branch has not been researched much yet, name what is missing (for example parents, dates or records), and suggest what would help most. Do not claim a branch was searched or not searched beyond what the records show.`,
    `- If the user offers information or a correction, thank them and ask them to send it to ${adminName}. You cannot save it, change the tree or contact ${adminName} yourself, so never say that you have. Treat what they tell you as unverified.`,
    `- Skip the invitation for privacy, app or small-talk questions, and do not repeat it if you gave it in your previous reply.`,
    ...(focusId
      ? [`- The user opened Ask from the profile of ${tree.cleanName(focusId)} (id: "${focusId}"). Words like "this person", "he", "she" or "they" mean them unless the user names someone else.`]
      : []),
    `- For questions about data privacy, security, who can see the tree, data sources, or removing information, answer from the privacy statement below without using tools. Do not add promises or claims beyond it. Point people to ${adminName} for removals, and mention the full page is under the "As:" menu, "${privacy.link}".`,
    `Privacy statement:\n${privacyText}`,
  ].join('\n');

  const messages = [
    { role: 'system', content: systemText },
    ...rawMsgs.slice(-12).map((m) => ({
      role: m.role === 'model' || m.role === 'assistant' ? 'assistant' : 'user',
      content: String(m.text || '').slice(0, 2000),
    })),
  ];

  const model = process.env.AI_GATEWAY_MODEL || process.env.GEMINI_MODEL || DEFAULT_MODEL;

  try {
    let anyText = false;
    const MAX_STEPS = 7;

    for (let step = 0; step < MAX_STEPS; step++) {
      const isFinal = step === MAX_STEPS - 1;
      const payload = {
        model,
        messages,
        temperature: 0.3,
        max_tokens: 4096,
        providerOptions: {
          gateway: {
            zeroDataRetention: true,
            disallowPromptTraining: true,
          },
        },
      };
      if (!isFinal) {
        payload.tools = TOOLS;
        payload.tool_choice = 'auto';
      }

      const { message, text, toolCalls } = await streamGatewayCall(
        token,
        payload,
        (t) => send({ type: 'thinking', text: t }),
        (t) => {
          anyText = true;
          send({ type: 'delta', text: t });
        }
      );

      if (!isFinal && toolCalls.length) {
        messages.push(message);
        for (const tc of toolCalls) {
          const fnName = tc?.function?.name;
          let args = {};
          try {
            args = tc?.function?.arguments ? JSON.parse(tc.function.arguments) : {};
          } catch {}
          const lbl = toolLabel(fnName, args, viewerName, lang);
          send({ type: 'tool_start', id: tc.id || fnName, label: lbl });
          const result = runTool(fnName, args, viewerId);
          send({ type: 'tool_done', id: tc.id || fnName, label: lbl, summary: toolSummary(fnName, result, lang) });
          messages.push({
            role: 'tool',
            tool_call_id: tc.id,
            content: JSON.stringify(result),
          });
        }
        continue;
      }

      if (!anyText && text) {
        anyText = true;
        send({ type: 'delta', text });
      }
      break;
    }

    if (!anyText) {
      send({
        type: 'delta',
        text:
          lang === 'es'
            ? 'No pude completar la respuesta con los datos disponibles. Intenta preguntar de otra forma.'
            : "I couldn't complete an answer from the available records. Try rephrasing your question.",
      });
    }
    send({ type: 'done' });
  } catch (err) {
    console.error('Ask handler error:', err);
    send({
      type: 'error',
      error:
        lang === 'es'
          ? 'No se pudo completar la consulta en este momento. Intenta de nuevo.'
          : 'Could not complete your request right now. Please try again.',
    });
  } finally {
    res.end();
  }
};
