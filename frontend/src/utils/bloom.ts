// Bloom's taxonomy L1 to L6, shown as codes everywhere in the UI.
export const BLOOM_LEVELS: { code: string; name: string; value: string }[] = [
  { code: 'L1', name: 'Remember', value: 'Remember' },
  { code: 'L2', name: 'Understand', value: 'Understand' },
  { code: 'L3', name: 'Apply', value: 'Apply' },
  { code: 'L4', name: 'Analyse', value: 'Analyze' },
  { code: 'L5', name: 'Evaluate', value: 'Evaluate' },
  { code: 'L6', name: 'Create', value: 'Create' },
];

/** Levels a SmartQP paper may use (papers stop at L4 Analyse). */
export const PAPER_BLOOM_LEVELS = BLOOM_LEVELS.slice(0, 4);

/** Command verbs per level, as listed in the faculty's Bloom table (Revised Bloom's Taxonomy action verbs). */
// The faculty's Bloom verb table (page 5 of "Blooms Taxonomy - LoL HoL"); questions use only these verbs.
export const BLOOM_VERBS: Record<string, string[]> = {
  L1: ['arrange', 'define', 'describe', 'duplicate', 'identify', 'label', 'list', 'match', 'name', 'order', 'outline', 'recite',
       'recognize', 'relate', 'repeat', 'reproduce', 'select', 'state', 'tabulate', 'tell'],
  L2: ['classify', 'compare', 'compute', 'convert', 'contrast', 'defend', 'describe', 'differentiate', 'distinguish', 'estimate',
       'explain', 'extrapolate', 'generalize', 'interpolate', 'locate', 'paraphrase', 'predict', 'recognize', 'review', 'summarize', 'translate'],
  L3: ['apply', 'change', 'choose', 'calculate', 'classify', 'demonstrate', 'determine', 'employ', 'examine', 'illustrate', 'interpret',
       'modify', 'operate', 'practice', 'predict', 'prepare', 'produce', 'restructure', 'schedule', 'sketch', 'solve', 'use'],
  L4: ['analyze', 'appraise', 'break down', 'calculate', 'categorize', 'compare', 'contrast', 'criticize', 'debate', 'diagram',
       'differentiate', 'discriminate', 'distinguish', 'examine', 'experiment', 'identify', 'infer', 'inventory', 'relate', 'separate',
       'subdivide', 'test'],
};

const NAME_TO_CODE: Record<string, string> = {
  remember: 'L1', knowledge: 'L1', understand: 'L2', comprehension: 'L2', apply: 'L3', application: 'L3',
  analyse: 'L4', analyze: 'L4', analysis: 'L4', evaluate: 'L5', evaluation: 'L5', create: 'L6', synthesis: 'L6',
};

export const bloomCode = (level?: string | null): string => {
  if (!level) return '';
  const m = /^L\s*([1-6])/i.exec(level.trim());
  if (m) return `L${m[1]}`;
  return NAME_TO_CODE[level.trim().toLowerCase()] || '';
};

/** Bloom's level shown as its code only ("L4", not "L4 Analyse") for a question or category carrying
 *  bloom_code and/or bloom_level. A fallback such as 'L2 Understand' is shown as 'L2'. */
export const bloomLabel = (q: { bloom_code?: string | null; bloom_level?: string | null } | string | null | undefined, fallback = ''): string => {
  const fb = bloomCode(fallback) || fallback;
  if (!q) return fb;
  const code = typeof q === 'string' ? bloomCode(q) : bloomCode(q.bloom_code || q.bloom_level || '');
  if (code) return code;
  return typeof q === 'string' ? (bloomCode(q) || q) : (bloomCode(q.bloom_level || '') || fb);
};

/** Fallback maximum Bloom level for a CO when its statement is unavailable: by position, between L2 and L4. */
export const maxBloomLevelForCO = (co?: string | null): { code: string; name: string; value: string } => {
  if (!co) return BLOOM_LEVELS[2];
  const m = /CO\s*(\d+)/i.exec(co.trim());
  if (m) {
    const k = parseInt(m[1], 10);
    const idx = Math.min(Math.max(k - 1, 1), 3);
    return BLOOM_LEVELS[idx];
  }
  return BLOOM_LEVELS[2];
};

