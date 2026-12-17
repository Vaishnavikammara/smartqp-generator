import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiClient } from '../../api/client';
import { MessageSquareWarning, Plus, Send, Trash2, Loader2, CheckCircle2, Sparkles } from 'lucide-react';

/** One editable correction comment for the faculty. */
interface Draft {
  key: string;
  include: boolean;
  question_id: number | null;
  set_label?: string;
  question_number?: number;
  sub_label?: string | null;
  question_excerpt?: string;
  action: 'regenerate' | 'set_bloom' | 'note';
  target_bloom?: string | null;
  comment: string;
  source: 'shap' | 'moderator';
}

const ACTION_LABEL: Record<string, string> = {
  regenerate: 'Replace with a new question',
  set_bloom: 'Rewrite at Bloom level…',
  note: 'Faculty edits by hand',
};

/**
 * Last section of the SHAP report: comments that go back to the faculty for corrections.
 * Comments are drafted from what the report measured; the moderator edits, removes or adds comments,
 * then sends them. The paper goes to "Changes requested" and the faculty sees each comment in their portal.
 */
export const SendCorrectionsPanel: React.FC<{ reportId?: number; paperId: number; paperStatus?: string; questions: any[] }> = ({
  reportId, paperId, paperStatus, questions,
}) => {
  const navigate = useNavigate();
  const [general, setGeneral] = useState('');
  const [items, setItems] = useState<Draft[]>([]);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const [sent, setSent] = useState<{ round: number; count: number } | null>(null);
  const [pickQ, setPickQ] = useState<string>('');

  useEffect(() => {
    if (!reportId) { setLoading(false); return; }   // no SHAP report: the moderator writes the comments
    setLoading(true);
    apiClient.getShapDraftComments(reportId)
      .then(r => {
        setGeneral(r.data.general || '');
        setItems(r.data.comments.map((c: any, i: number) => ({ ...c, key: `d${i}`, include: true })));
      })
      .catch(() => setError('Could not draft comments from this report; you can still write them yourself.'))
      .finally(() => setLoading(false));
  }, [reportId]);

  const qById = useMemo(() => Object.fromEntries(questions.map((q: any) => [q.question_id, q])), [questions]);
  const update = (key: string, patch: Partial<Draft>) => setItems(xs => xs.map(x => (x.key === key ? { ...x, ...patch } : x)));

  const addForQuestion = () => {
    const q = qById[Number(pickQ)];
    if (!q) return;
    setItems(xs => [...xs, {
      key: `m${Date.now()}`, include: true, question_id: q.question_id, set_label: q.set, question_number: q.number,
      sub_label: q.label || null, question_excerpt: q.text, action: 'regenerate', target_bloom: null, comment: '', source: 'moderator',
    }]);
    setPickQ('');
  };

  const chosen = items.filter(x => x.include && x.comment.trim());
  const invalid = chosen.some(x => x.action === 'set_bloom' && !x.target_bloom);
  const closed = (paperStatus || '').toUpperCase() === 'APPROVED';

  const send = async () => {
    setSending(true);
    setError('');
    try {
      const r = await apiClient.sendCorrections(paperId, {
        report_id: reportId, general_comment: general.trim(),
        comments: chosen.map(x => ({ question_id: x.question_id, action: x.action, target_bloom: x.target_bloom, comment: x.comment.trim(), source: x.source })),
      });
      setSent({ round: r.data.review_round, count: r.data.comments.length });
    } catch (e: any) {
      setError(e.response?.data?.detail || 'Could not send the comments.');
    } finally { setSending(false); }
  };

  if (sent) {
    return (
      <section className="bg-emerald-500/10 border border-emerald-500/40 rounded-3xl p-5 text-emerald-100">
        <p className="text-sm font-black flex items-center gap-2"><CheckCircle2 className="w-5 h-5" />Sent back to the faculty (review round {sent.round})</p>
        <p className="text-xs mt-1">{sent.count} question comment(s){general.trim() ? ' and a general comment' : ''} are now in the faculty's portal. The paper's status is <b>Changes requested</b>; it returns to your queue when the faculty resubmits.</p>
        <button onClick={() => navigate('/moderator/pending')} className="mt-3 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-100 rounded-xl text-xs font-semibold">Back to pending submissions</button>
      </section>
    );
  }

  return (
    <section className="bg-slate-900/90 border border-amber-500/40 rounded-3xl p-5 shadow-xl space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-black text-white flex items-center gap-2"><MessageSquareWarning className="w-4 h-4 text-amber-300" />Comments for the faculty (corrections)</h2>
          <p className="text-[11px] text-slate-400 mt-1 max-w-3xl">
            {reportId ? "Drafted from this report's findings. Edit, untick or add comments, then send them back." : 'Add a comment on any question (or the whole paper), then send them back.'} For each comment the faculty can let SmartQP
            make the change (a new question, or one at the Bloom level you set) or edit by hand, and then resubmit the paper to you.
          </p>
        </div>
        <span className="text-[11px] text-slate-400 font-mono">{chosen.length} comment(s) selected</span>
      </div>

      {loading ? (
        <p className="text-xs text-slate-400 flex items-center gap-2"><Loader2 className="w-4 h-4 animate-spin" />Drafting comments from the report…</p>
      ) : (
        <>
          <div>
            <label className="text-[11px] font-bold text-slate-300 uppercase tracking-wider">General comment on the paper</label>
            <textarea value={general} onChange={e => setGeneral(e.target.value)} rows={3}
                      placeholder="Overall remarks for the faculty (optional)"
                      className="mt-1 w-full bg-slate-950 border border-slate-700 rounded-xl p-2.5 text-xs text-slate-100 focus:outline-none focus:border-amber-400" />
          </div>

          <div className="space-y-2.5">
            {items.length === 0 && <p className="text-xs text-slate-400">{reportId ? 'No question needs a correction according to this report. You can still add a comment below.' : 'No comments yet: choose a question below to add one.'}</p>}
            {items.map(x => (
              <div key={x.key} className={`border rounded-2xl p-3 ${x.include ? 'border-slate-700 bg-slate-950/60' : 'border-slate-800 opacity-50'}`}>
                <div className="flex items-start gap-3">
                  <input type="checkbox" checked={x.include} onChange={e => update(x.key, { include: e.target.checked })}
                         className="mt-1 accent-amber-400" aria-label="Include this comment" />
                  <div className="flex-1 min-w-0 space-y-2">
                    <div className="flex flex-wrap items-center gap-2 text-[11px]">
                      <span className="font-mono font-bold text-amber-200">{x.set_label} · Q{x.question_number}{x.sub_label || ''}</span>
                      {x.source === 'shap' && <span className="px-1.5 py-0.5 rounded bg-teal-500/20 text-teal-200 flex items-center gap-1"><Sparkles className="w-3 h-3" />from SHAP</span>}
                      <span className="text-slate-400 truncate max-w-xl">{x.question_excerpt}</span>
                    </div>
                    <textarea value={x.comment} onChange={e => update(x.key, { comment: e.target.value })} rows={2}
                              placeholder="What should the faculty change?"
                              className="w-full bg-slate-900 border border-slate-700 rounded-xl p-2 text-xs text-slate-100 focus:outline-none focus:border-amber-400" />
                    <div className="flex flex-wrap items-center gap-2">
                      <select value={x.action} onChange={e => update(x.key, { action: e.target.value as Draft['action'] })}
                              className="bg-slate-900 border border-slate-700 rounded-lg px-2 py-1 text-[11px] text-slate-100" aria-label="Action">
                        {Object.entries(ACTION_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                      </select>
                      {x.action === 'set_bloom' && (
                        <select value={x.target_bloom || ''} onChange={e => update(x.key, { target_bloom: e.target.value || null })}
                                className={`bg-slate-900 border rounded-lg px-2 py-1 text-[11px] text-slate-100 ${x.target_bloom ? 'border-slate-700' : 'border-rose-500'}`} aria-label="Target Bloom level">
                          <option value="">Choose level</option>
                          {['L1', 'L2', 'L3', 'L4'].map(l => <option key={l} value={l}>{l}</option>)}
                        </select>
                      )}
                      <button onClick={() => setItems(xs => xs.filter(y => y.key !== x.key))} className="ml-auto p-1 text-slate-500 hover:text-rose-400" title="Remove comment">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select value={pickQ} onChange={e => setPickQ(e.target.value)}
                    className="bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-[11px] text-slate-100 max-w-md" aria-label="Question to comment on">
              <option value="">Add a comment on another question…</option>
              {questions.map((q: any) => (
                <option key={q.question_id} value={q.question_id}>{q.set} · Q{q.number}{q.label} · {q.text.slice(0, 70)}</option>
              ))}
            </select>
            <button onClick={addForQuestion} disabled={!pickQ} className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-slate-800 text-slate-100 hover:bg-slate-700 disabled:opacity-40">
              <Plus className="w-3.5 h-3.5" /> Add
            </button>
          </div>

          {error && <p className="text-xs text-rose-300">{error}</p>}
          {invalid && <p className="text-xs text-rose-300">Choose a Bloom level for every "Rewrite at Bloom level" comment.</p>}
          <div className="flex justify-end">
            <button onClick={send} disabled={sending || closed || invalid || (!chosen.length && !general.trim())}
                    className="flex items-center gap-2 px-4 py-2.5 bg-amber-400 hover:bg-amber-300 text-slate-950 font-extrabold rounded-xl text-xs disabled:opacity-40">
              {sending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
              {closed ? 'Paper already approved' : 'Send back to faculty for corrections'}
            </button>
          </div>
        </>
      )}
    </section>
  );
};
