import React, { useEffect, useState } from 'react';
import { apiClient } from '../api/client';
import { CheckCircle2, ClipboardCheck, Loader2, Sparkles, Wand2, PencilLine, MessageSquare } from 'lucide-react';

const ACTION_TEXT: Record<string, string> = {
  regenerate: 'Replace with a new question',
  set_bloom: 'Rewrite at Bloom level',
  note: 'Edit by hand',
};

/**
 * Faculty portal: the moderator's correction comments for this paper. Each comment can be applied by
 * SmartQP (new question / question at the requested Bloom level) or marked done after editing by hand.
 * When every comment is handled the faculty resubmits the paper to the moderator.
 */
export const ModeratorCorrections: React.FC<{ paperId: number; editable: boolean; onChanged: () => void; onResubmit?: () => void }> = ({
  paperId, editable, onChanged, onResubmit,
}) => {
  const [rows, setRows] = useState<any[]>([]);
  const [busy, setBusy] = useState<string>('');
  const [error, setError] = useState('');
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [loaded, setLoaded] = useState(false);

  const load = () =>
    apiClient.getCorrectionComments(paperId)
      .then(r => setRows(r.data))
      .catch(() => setRows([]))
      .finally(() => setLoaded(true));

  useEffect(() => { load(); }, [paperId]);

  if (!loaded || rows.length === 0) return null;
  const latest = Math.max(...rows.map(r => r.review_round || 1));
  const current = rows.filter(r => (r.review_round || 1) === latest);
  const earlier = rows.filter(r => (r.review_round || 1) !== latest);
  const open = current.filter(r => r.status === 'open');
  const autoOpen = open.filter(r => r.action !== 'note' && r.question_id);

  const run = async (key: string, fn: () => Promise<any>) => {
    setBusy(key);
    setError('');
    try {
      await fn();
      await load();
      onChanged();
    } catch (e: any) {
      setError(e.response?.data?.detail || 'Could not apply this comment.');
    } finally { setBusy(''); }
  };

  const badge = (s: string) =>
    s === 'applied' ? 'bg-emerald-100 text-emerald-800 border-emerald-200'
      : s === 'resolved' ? 'bg-sky-100 text-sky-800 border-sky-200'
      : 'bg-amber-100 text-amber-800 border-amber-200';
  const badgeText = (s: string) => (s === 'applied' ? 'Applied by SmartQP' : s === 'resolved' ? 'Done' : 'To do');

  return (
    <section className="bg-white border-2 border-amber-300 rounded-2xl p-5 space-y-4 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-2">
            <ClipboardCheck className="w-5 h-5 text-amber-600" /> Moderator's correction comments
            <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">Review round {latest}</span>
          </h3>
          <p className="text-xs text-slate-500 mt-1">
            {open.length === 0
              ? 'Every comment has been handled. Resubmit the paper to send it back to the moderator.'
              : `${open.length} of ${current.length} comment(s) still to do. "Apply" lets SmartQP make the change; for "Edit by hand" comments, edit the question below and then mark the comment done.`}
          </p>
        </div>
        {editable && (
          <div className="flex gap-2">
            {autoOpen.length > 1 && (
              <button onClick={() => run('all', () => apiClient.applyAllCorrectionComments(paperId))} disabled={!!busy}
                      className="flex items-center gap-1.5 px-3.5 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold disabled:opacity-50">
                {busy === 'all' ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Wand2 className="w-3.5 h-3.5" />}
                Apply all ({autoOpen.length})
              </button>
            )}
            {open.length === 0 && onResubmit && (
              <button onClick={onResubmit} className="px-3.5 py-2 bg-orange-600 hover:bg-orange-700 text-white rounded-xl text-xs font-extrabold">
                Resubmit to moderator
              </button>
            )}
          </div>
        )}
      </div>
      {error && <p className="text-xs font-semibold text-rose-600">{error}</p>}

      <div className="space-y-2.5">
        {current.map(c => (
          <div key={c.id} className="border border-slate-200 rounded-xl p-3 bg-slate-50/60">
            <div className="flex flex-wrap items-center gap-2 text-[11px]">
              <span className="font-mono font-extrabold text-slate-800">
                {c.question_id ? `${c.set_label} · Q${c.question_number}${c.sub_label || ''}` : 'Whole paper'}
              </span>
              <span className={`px-2 py-0.5 rounded-full border font-bold ${badge(c.status)}`}>{badgeText(c.status)}</span>
              {c.question_id && (
                <span className="px-2 py-0.5 rounded-full bg-white border border-slate-200 text-slate-600">
                  {ACTION_TEXT[c.action] || c.action}{c.action === 'set_bloom' && c.target_bloom ? ` ${c.target_bloom}` : ''}
                </span>
              )}
              {c.source === 'shap' && <span className="flex items-center gap-1 text-teal-700"><Sparkles className="w-3 h-3" />SHAP finding</span>}
              <span className="ml-auto text-slate-400">{c.created_by_name}</span>
            </div>
            <p className="text-xs text-slate-900 mt-1.5 flex gap-1.5 whitespace-pre-line"><MessageSquare className="w-3.5 h-3.5 text-amber-600 shrink-0 mt-0.5" />{c.comment}</p>
            {c.question_excerpt && c.status === 'open' && <p className="text-[11px] text-slate-500 mt-1 italic line-clamp-2">Question: {c.question_excerpt}</p>}
            {c.status === 'applied' && c.text_after && (
              <div className="mt-2 text-[11px] grid gap-1">
                <p className="text-slate-500 line-through line-clamp-2">{c.text_before}</p>
                <p className="text-emerald-800 font-medium line-clamp-3">{c.text_after}</p>
              </div>
            )}
            {c.faculty_note && <p className="text-[11px] text-sky-800 mt-1">Your reply: {c.faculty_note}</p>}
            {editable && c.status === 'open' && (
              <div className="flex flex-wrap items-center gap-2 mt-2.5">
                {c.action !== 'note' && c.question_id && (
                  <button onClick={() => run(`a${c.id}`, () => apiClient.applyCorrectionComment(paperId, c.id))} disabled={!!busy}
                          className="flex items-center gap-1 px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-[11px] font-bold disabled:opacity-50">
                    {busy === `a${c.id}` ? <Loader2 className="w-3 h-3 animate-spin" /> : <Wand2 className="w-3 h-3" />} Apply
                  </button>
                )}
                <input value={notes[c.id] || ''} onChange={e => setNotes(n => ({ ...n, [c.id]: e.target.value }))}
                       placeholder="Reply to the moderator (optional)"
                       className="flex-1 min-w-[180px] px-2.5 py-1.5 border border-slate-200 rounded-lg text-[11px] bg-white" />
                <button onClick={() => run(`r${c.id}`, () => apiClient.resolveCorrectionComment(paperId, c.id, notes[c.id]))} disabled={!!busy}
                        className="flex items-center gap-1 px-3 py-1.5 bg-white border border-slate-300 hover:bg-slate-100 text-slate-700 rounded-lg text-[11px] font-bold disabled:opacity-50">
                  {busy === `r${c.id}` ? <Loader2 className="w-3 h-3 animate-spin" /> : <PencilLine className="w-3 h-3" />} Mark as done
                </button>
              </div>
            )}
          </div>
        ))}
      </div>

      {earlier.length > 0 && (
        <details className="text-[11px] text-slate-500">
          <summary className="cursor-pointer font-semibold">Earlier review rounds ({earlier.length} comments)</summary>
          <ul className="mt-2 space-y-1 pl-4 list-disc">
            {earlier.map(c => (
              <li key={c.id}>
                Round {c.review_round} · {c.question_id ? `${c.set_label} Q${c.question_number}${c.sub_label || ''}` : 'Whole paper'}: {c.comment}
                <span className="ml-1 font-semibold">({c.status === 'applied' ? 'applied' : c.status === 'resolved' ? 'done' : c.status})</span>
                {c.status !== 'applied' && c.status !== 'resolved' ? null : <CheckCircle2 className="inline w-3 h-3 ml-1 text-emerald-600" />}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
};
