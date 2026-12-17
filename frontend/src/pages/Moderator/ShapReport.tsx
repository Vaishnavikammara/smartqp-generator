import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { apiClient } from '../../api/client';
import { SendCorrectionsPanel } from './SendCorrectionsPanel';
import { useFeatures } from '../../utils/features';
import {
  ArrowLeft, Download, Loader2, RefreshCw, Info, AlertTriangle, AlertOctagon, CheckCircle2,
  BarChart3, ListChecks, Table2, Brain, ChevronDown, ChevronRight,
} from 'lucide-react';

// Diverging pair for SHAP polarity (colour-blind safe: blue vs orange) + sign on every value.
const POS = '#60a5fa';
const NEG = '#fb923c';
// Sequential ramp (one hue) for "feature value" in the summary plot: low -> high.
const seq = (t: number) => {
  const a = [22, 78, 99], b = [103, 232, 249];
  const c = a.map((v, i) => Math.round(v + (b[i] - v) * Math.max(0, Math.min(1, t))));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
};
const fmt = (v: number, d = 2) => `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(d)}`;

interface Contribution { feature: string; label: string; display: string; shap: number; value: number; ideal?: string; weight?: number; rubric_subscore?: number }

const Card: React.FC<{ title: string; icon?: React.ReactNode; right?: React.ReactNode; children: React.ReactNode }> = ({ title, icon, right, children }) => (
  <section className="bg-slate-900/90 border border-slate-800 rounded-3xl p-5 shadow-xl">
    <div className="flex items-center justify-between mb-4 gap-3">
      <h2 className="text-sm font-black text-white flex items-center gap-2">{icon}{title}</h2>
      {right}
    </div>
    {children}
  </section>
);

/** Diverging horizontal SHAP bars around a zero line; hover shows the exact value. */
const ShapBars: React.FC<{ items: Contribution[]; labelWidth?: number; compact?: boolean }> = ({ items, labelWidth = 220, compact }) => {
  const [hover, setHover] = useState<number | null>(null);
  const max = Math.max(1e-6, ...items.map(i => Math.abs(i.shap)));
  const rowH = compact ? 22 : 28;
  return (
    <div className="space-y-0.5">
      {items.map((it, k) => {
        const pct = (Math.abs(it.shap) / max) * 50;
        const pos = it.shap >= 0;
        return (
          <div key={it.feature} className={`flex items-center gap-3 rounded-lg px-1 ${hover === k ? 'bg-slate-800/70' : ''}`}
               style={{ height: rowH }} onMouseEnter={() => setHover(k)} onMouseLeave={() => setHover(null)}
               title={`${it.label} = ${it.display}  →  SHAP ${fmt(it.shap, 3)} points`}>
            <div className="text-[11px] text-slate-300 truncate shrink-0" style={{ width: labelWidth }}>
              {it.label} <span className="text-slate-500 font-mono">= {it.display}</span>
            </div>
            <div className="relative flex-1 h-full">
              <div className="absolute top-1 bottom-1 left-1/2 w-px bg-slate-600" />
              <div className="absolute top-1/2 -translate-y-1/2 h-3 rounded"
                   style={{ background: pos ? POS : NEG, left: pos ? '50%' : `${50 - pct}%`, width: `${Math.max(pct, 0.4)}%`,
                            borderRadius: pos ? '0 4px 4px 0' : '4px 0 0 4px' }} />
            </div>
            <div className="w-16 text-right text-[11px] font-mono text-slate-200 shrink-0">{fmt(it.shap)}</div>
          </div>
        );
      })}
    </div>
  );
};

/** Bar list for a distribution (single series, so no legend: the title names it). */
const DistBars: React.FC<{ title: string; rows: { label: string; value: number; note?: string }[]; color: string }> = ({ title, rows, color }) => {
  const max = Math.max(1, ...rows.map(r => r.value));
  return (
    <div>
      <p className="text-[11px] font-bold text-slate-400 uppercase tracking-wider mb-2">{title}</p>
      <div className="space-y-1.5">
        {rows.length === 0 && <p className="text-xs text-slate-500">No data</p>}
        {rows.map(r => (
          <div key={r.label} className="flex items-center gap-2" title={`${r.label}: ${r.value}${r.note ? ` (${r.note})` : ''}`}>
            <span className="w-32 text-[11px] text-slate-300 truncate">{r.label}</span>
            <div className="flex-1 h-3 bg-slate-800 rounded">
              <div className="h-3 rounded" style={{ width: `${(r.value / max) * 100}%`, background: color, borderRadius: '0 4px 4px 0' }} />
            </div>
            <span className="w-14 text-right text-[11px] font-mono text-slate-200">{r.value}</span>
            {r.note && <span className="text-[10px] text-slate-500 w-8">{r.note}</span>}
          </div>
        ))}
      </div>
    </div>
  );
};

/** SHAP summary (beeswarm-style) plot: one row per feature, one dot per question. */
const SummaryPlot: React.FC<{ rows: any[]; questions: any[] }> = ({ rows, questions }) => {
  const [tip, setTip] = useState<{ x: number; y: number; text: string } | null>(null);
  const W = 760, labelW = 190, rowH = 30, top = 10, plotW = W - labelW - 30;
  const all = rows.flatMap(r => r.points.map((p: any) => p.shap));
  const ext = Math.max(0.5, ...all.map((v: number) => Math.abs(v)));
  const X = (v: number) => labelW + ((v + ext) / (2 * ext)) * plotW;
  const H = top + rows.length * rowH + 34;
  const qById = useMemo(() => Object.fromEntries(questions.map(q => [q.question_id, q])), [questions]);
  return (
    <div className="relative overflow-x-auto">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ minWidth: 560 }} onMouseLeave={() => setTip(null)}>
        <line x1={X(0)} x2={X(0)} y1={top} y2={H - 30} stroke="#475569" />
        {rows.map((r, i) => {
          const y = top + i * rowH + rowH / 2;
          // deterministic jitter: spread points sharing similar SHAP values vertically
          const sorted = [...r.points].sort((a: any, b: any) => a.shap - b.shap);
          let prevX = -1e9, lane = 0;
          return (
            <g key={r.feature}>
              <line x1={labelW} x2={W - 30} y1={y} y2={y} stroke="#1e293b" />
              <text x={labelW - 8} y={y + 4} textAnchor="end" fontSize="11" fill="#cbd5e1">{r.label}</text>
              {sorted.map((p: any, k: number) => {
                const x = X(p.shap);
                lane = Math.abs(x - prevX) < 5 ? lane + 1 : 0;
                prevX = x;
                const dy = (lane % 2 ? 1 : -1) * Math.ceil(lane / 2) * 4;
                const q = qById[p.question_id];
                return (
                  <circle key={k} cx={x} cy={y + Math.max(-11, Math.min(11, dy))} r={4.2} fill={seq(p.value_norm)}
                          stroke="#0f172a" strokeWidth={1}
                          onMouseEnter={() => setTip({ x, y, text: `${q ? `${q.set} Q${q.number}${q.label}` : ''}: ${r.label}, SHAP ${fmt(p.shap, 3)}` })} />
                );
              })}
            </g>
          );
        })}
        {[-ext, -ext / 2, 0, ext / 2, ext].map(v => (
          <text key={v} x={X(v)} y={H - 14} fontSize="10" textAnchor="middle" fill="#94a3b8">{v.toFixed(1)}</text>
        ))}
        <text x={labelW + plotW / 2} y={H - 1} fontSize="10" textAnchor="middle" fill="#94a3b8">SHAP value (points of predicted question quality)</text>
      </svg>
      {tip && (
        <div className="absolute pointer-events-none bg-slate-950 border border-slate-700 text-[11px] text-slate-200 px-2 py-1 rounded-lg shadow-xl"
             style={{ left: `${(tip.x / W) * 100}%`, top: tip.y - 6, transform: 'translate(-50%, -100%)' }}>{tip.text}</div>
      )}
      <div className="flex items-center gap-2 text-[10px] text-slate-400 mt-1">
        <span>Feature value: low</span>
        <div className="h-2 w-28 rounded" style={{ background: `linear-gradient(90deg, ${seq(0)}, ${seq(1)})` }} />
        <span>high</span>
      </div>
    </div>
  );
};

export const ShapReport: React.FC = () => {
  const { reportId } = useParams();
  const navigate = useNavigate();
  const features = useFeatures();
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [showTable, setShowTable] = useState(false);
  const [setFilter, setSetFilter] = useState('ALL');
  const [openQ, setOpenQ] = useState<Record<number, boolean>>({});
  const [history, setHistory] = useState<any[]>([]);

  useEffect(() => {
    if (!reportId || (features && !features.shap_analysis)) return;
    setError('');
    apiClient.getShapReport(Number(reportId))
      .then(r => { setData(r.data); return apiClient.listShapReports(r.data.report.paper.id); })
      .then(h => setHistory(h.data))
      .catch(e => setError(e.response?.data?.detail || 'Could not load the SHAP report.'));
  }, [reportId, features]);

  const rep = data?.report;
  const sets: string[] = useMemo(() => Array.from(new Set((rep?.question_explanations || []).map((q: any) => q.set))) as string[], [rep]);
  const questions = (rep?.question_explanations || []).filter((q: any) => setFilter === 'ALL' || q.set === setFilter);

  const downloadPdf = async () => {
    setBusy(true);
    try {
      const res = await apiClient.downloadShapReportPdf(Number(reportId));
      const url = URL.createObjectURL(res.data as any);
      const a = document.createElement('a');
      a.href = url;
      a.download = `SHAP_Analysis_Paper${rep.paper.id}_Rev${rep.revision.version_number ?? 0}_Report${reportId}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e: any) {
      setError('PDF download failed.');
    } finally { setBusy(false); }
  };

  const regenerate = async () => {
    setBusy(true);
    try {
      const r = await apiClient.generateShapAnalysis(rep.paper.id);
      navigate(`/moderator/shap-reports/${r.data.report_id}`);
    } catch (e: any) {
      setError(e.response?.data?.detail || 'SHAP analysis failed.');
    } finally { setBusy(false); }
  };

  if (features && !features.shap_analysis) {
    return (
      <div className="p-6 bg-slate-900/90 border border-slate-800 rounded-3xl text-sm text-slate-300">
        SHAP analysis is turned off on this server. Correction comments for the faculty can be sent from the paper's review page.
        <button onClick={() => navigate('/moderator/pending')} className="ml-3 underline text-teal-300">Pending submissions</button>
      </div>
    );
  }
  if (error && !rep) return <div className="p-4 bg-rose-500/20 border border-rose-500/40 rounded-2xl text-sm text-rose-200">{error}</div>;
  if (!rep) return <div className="flex items-center justify-center py-24 text-teal-400"><Loader2 className="w-8 h-8 animate-spin mr-3" />Loading SHAP report...</div>;

  const o = rep.overall;
  const sevStyle: Record<string, string> = {
    high: 'border-rose-500/40 bg-rose-500/10 text-rose-200', medium: 'border-amber-500/40 bg-amber-500/10 text-amber-100',
    low: 'border-sky-500/40 bg-sky-500/10 text-sky-100', info: 'border-slate-600 bg-slate-800/60 text-slate-200',
  };
  const sevIcon: Record<string, React.ReactNode> = {
    high: <AlertOctagon className="w-4 h-4 text-rose-300 shrink-0" />, medium: <AlertTriangle className="w-4 h-4 text-amber-300 shrink-0" />,
    low: <Info className="w-4 h-4 text-sky-300 shrink-0" />, info: <Brain className="w-4 h-4 text-slate-300 shrink-0" />,
  };
  const d = rep.distributions;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 bg-slate-900/90 border border-slate-800 p-6 rounded-3xl shadow-xl">
        <div className="min-w-0">
          <button onClick={() => navigate('/moderator/pending')} className="text-xs text-slate-400 hover:text-white flex items-center gap-1 mb-2">
            <ArrowLeft className="w-3.5 h-3.5" /> Pending submissions
          </button>
          <h1 className="text-xl font-black text-white tracking-tight flex items-center gap-2"><BarChart3 className="w-6 h-6 text-teal-400" />SHAP Analysis Report</h1>
          <p className="text-sm text-slate-300 mt-1 truncate">{rep.paper.title} · {rep.paper.course_code} {rep.paper.course}</p>
          <p className="text-[11px] text-slate-500 font-mono mt-1">
            Paper #{rep.paper.id} · Revision v{rep.revision.version_number ?? '–'} (ID {rep.revision.id ?? '–'}) · Report #{reportId} · {new Date(rep.generated_at).toLocaleString()}
          </p>
        </div>
        <div className="flex gap-2 shrink-0">
          <button onClick={() => navigate(`/moderator/papers/${rep.paper.id}`)} className="px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-xl text-xs font-semibold">Open paper</button>
          <button onClick={regenerate} disabled={busy} className="flex items-center gap-1.5 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-xl text-xs font-semibold disabled:opacity-50">
            <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} /> Re-analyse
          </button>
          <button onClick={downloadPdf} disabled={busy} className="flex items-center gap-1.5 px-3.5 py-2 bg-teal-500 hover:bg-teal-400 text-slate-950 font-extrabold rounded-xl text-xs disabled:opacity-50">
            <Download className="w-3.5 h-3.5" /> Download PDF
          </button>
        </div>
      </div>
      {error && <div className="p-3 bg-rose-500/20 border border-rose-500/40 rounded-2xl text-xs text-rose-200">{error}</div>}

      {/* Scope statement */}
      <div className="flex gap-3 p-4 rounded-2xl border border-sky-500/30 bg-sky-500/10 text-xs text-sky-100 leading-relaxed">
        <Info className="w-4 h-4 text-sky-300 shrink-0 mt-0.5" />
        <p>{rep.scope_statement}</p>
      </div>

      {/* KPI tiles */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { k: 'Predicted quality (model)', v: `${o.predicted_score.toFixed(1)}`, s: '/ 100 · AI evaluation estimate' },
          { k: 'Rubric score', v: `${o.rubric_score.toFixed(1)}`, s: '/ 100 · published rubric' },
          { k: 'Base value', v: o.base_value.toFixed(1), s: 'average prediction (background)' },
          { k: 'Grade', v: o.grade, s: `SHAP total ${fmt(o.shap_sum, 1)} points` },
        ].map(t => (
          <div key={t.k} className="bg-slate-900/90 border border-slate-800 rounded-2xl p-4">
            <p className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">{t.k}</p>
            <p className="text-2xl font-black text-white mt-1">{t.v}</p>
            <p className="text-[11px] text-slate-500 mt-0.5">{t.s}</p>
          </div>
        ))}
      </div>

      {/* Paper-level SHAP */}
      <Card title="Paper feature importance (SHAP)" icon={<BarChart3 className="w-4 h-4 text-teal-400" />}
            right={<button onClick={() => setShowTable(s => !s)} className="text-[11px] text-slate-300 hover:text-white flex items-center gap-1"><Table2 className="w-3.5 h-3.5" />{showTable ? 'Chart view' : 'Table view'}</button>}>
        <div className="flex items-center gap-4 text-[11px] text-slate-400 mb-3">
          <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded" style={{ background: POS }} />raises the predicted score (+)</span>
          <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded" style={{ background: NEG }} />lowers the predicted score (−)</span>
          <span className="ml-auto font-mono">base {o.base_value.toFixed(2)} + Σ SHAP {fmt(o.shap_sum)} = {o.predicted_score.toFixed(2)}</span>
        </div>
        {showTable ? (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="text-slate-400 border-b border-slate-700"><tr>
                <th className="text-left py-2">Feature</th><th className="text-right">Value</th><th className="text-left pl-4">Ideal</th>
                <th className="text-right">Weight</th><th className="text-right">Rubric sub-score</th><th className="text-right">SHAP</th></tr></thead>
              <tbody className="divide-y divide-slate-800 text-slate-200">
                {rep.paper_features.map((c: Contribution) => (
                  <tr key={c.feature}><td className="py-1.5">{c.label}</td><td className="text-right font-mono">{c.display}</td>
                    <td className="pl-4 text-slate-400">{c.ideal}</td><td className="text-right font-mono">{c.weight}</td>
                    <td className="text-right font-mono">{c.rubric_subscore?.toFixed(2)}</td><td className="text-right font-mono">{fmt(c.shap)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <ShapBars items={rep.paper_features} />}
        <p className="text-[10px] text-slate-500 mt-3">{o.method} · additivity error {o.additivity_max_error.toExponential(1)}</p>
      </Card>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {/* Recommendations */}
        <Card title={`Recommendations (${rep.recommendations.length})`} icon={<ListChecks className="w-4 h-4 text-teal-400" />}>
          <div className="space-y-2.5">
            {rep.recommendations.length === 0 && (
              <p className="text-xs text-emerald-200 flex items-center gap-2"><CheckCircle2 className="w-4 h-4" />No issues found.</p>
            )}
            {rep.recommendations.map((r: any, i: number) => (
              <div key={i} className={`border rounded-xl p-3 ${sevStyle[r.severity]}`}>
                <div className="flex gap-2 items-start">
                  {sevIcon[r.severity]}
                  <div className="min-w-0">
                    <p className="text-xs font-bold"><span className="uppercase text-[10px] tracking-wider opacity-80 mr-1.5">{r.severity}</span>{r.area}</p>
                    <p className="text-xs mt-0.5">{r.message}</p>
                    {r.detail?.length > 0 && (
                      <ul className="mt-1.5 space-y-0.5 text-[11px] opacity-90 list-disc pl-4">
                        {r.detail.slice(0, 8).map((x: string, j: number) => <li key={j} className="break-words">{x}</li>)}
                        {r.detail.length > 8 && <li>… and {r.detail.length - 8} more</li>}
                      </ul>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </Card>

        {/* Distributions */}
        <Card title="Coverage & distribution" icon={<BarChart3 className="w-4 h-4 text-teal-400" />}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <DistBars title="Marks by Bloom level" color="#2dd4bf" rows={d.bloom_marks.map((b: any) => ({ label: b.level, value: b.marks }))} />
            <DistBars title="Marks by Course Outcome" color="#2dd4bf"
                      rows={d.course_outcomes.map((c: any) => ({ label: c.co, value: c.marks, note: c.level }))} />
            <DistBars title="Questions by module" color="#2dd4bf" rows={d.modules.map((m: any) => ({ label: m.module, value: m.questions }))} />
            <DistBars title="Questions by difficulty" color="#2dd4bf" rows={Object.entries(d.difficulty).map(([k, v]) => ({ label: k, value: v as number }))} />
            <DistBars title="Question kinds" color="#2dd4bf" rows={Object.entries(d.question_kinds).map(([k, v]) => ({ label: k, value: v as number }))} />
            <DistBars title="Questions by marks" color="#2dd4bf" rows={d.marks.map((m: any) => ({ label: `${m.marks} marks`, value: m.questions }))} />
          </div>
          <p className="text-[11px] text-slate-400 mt-4">
            Topics covered {rep.coverage.topics_covered} of {rep.coverage.topics_total} · CO Bloom levels (from CO statements):{' '}
            {Object.entries(d.co_levels).map(([k, v]) => `${k}=${v}`).join(', ') || 'not available'}
          </p>
        </Card>
      </div>

      {/* Summary plot */}
      <Card title="Question-level summary plot (SHAP)" icon={<Brain className="w-4 h-4 text-teal-400" />}>
        <p className="text-[11px] text-slate-400 mb-3">Each dot is one question. Position = how much that feature moved the Question Quality Model's prediction; colour = the feature's value for that question. Rows are ordered by mean |SHAP|.</p>
        <SummaryPlot rows={rep.summary_plot} questions={rep.question_explanations} />
      </Card>

      {/* Question-level explanations */}
      <Card title="Question-level explanations" icon={<ListChecks className="w-4 h-4 text-teal-400" />}
            right={
              <div className="flex gap-1 text-[11px] font-bold">
                {['ALL', ...sets].map(s => (
                  <button key={s} onClick={() => setSetFilter(s)}
                          className={`px-2.5 py-1 rounded-lg ${setFilter === s ? 'bg-teal-500 text-slate-950' : 'text-slate-400 hover:text-white hover:bg-slate-800'}`}>{s === 'ALL' ? 'All sets' : s}</button>
                ))}
              </div>
            }>
        <div className="space-y-2">
          {questions.map((q: any) => {
            const open = !!openQ[q.question_id];
            const tone = q.predicted_score >= 85 ? 'text-emerald-300' : q.predicted_score >= 70 ? 'text-teal-300' : q.predicted_score >= 55 ? 'text-amber-300' : 'text-rose-300';
            return (
              <div key={q.question_id} className="border border-slate-800 rounded-2xl">
                <button onClick={() => setOpenQ(o2 => ({ ...o2, [q.question_id]: !open }))} className="w-full text-left p-3 flex gap-3 items-start hover:bg-slate-800/40 rounded-2xl">
                  {open ? <ChevronDown className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" /> : <ChevronRight className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" />}
                  <div className="flex-1 min-w-0">
                    <p className="text-[11px] text-slate-400 font-mono">
                      {q.set} · Q{q.number}{q.label} · {q.marks}M · {q.bloom} · {q.co || 'no CO'} (CO level {q.co_level}) · {q.difficulty}
                    </p>
                    <p className="text-xs text-slate-100 mt-0.5 line-clamp-2">{q.text}</p>
                  </div>
                  <div className="text-right shrink-0">
                    <p className={`text-lg font-black ${tone}`}>{q.predicted_score.toFixed(1)}</p>
                    <p className="text-[10px] text-slate-500">rubric {q.rubric_score.toFixed(1)}</p>
                  </div>
                </button>
                {open && (
                  <div className="px-4 pb-4">
                    <ShapBars items={q.contributions} compact labelWidth={230} />
                    <p className="text-[10px] text-slate-500 mt-2 font-mono">base {rep.question_model.base?.toFixed(2)} + Σ SHAP = {q.predicted_score.toFixed(2)}</p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </Card>

      {/* Model cards + history */}
      <Card title="Evaluation models (model cards)" icon={<Brain className="w-4 h-4 text-teal-400" />}>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {rep.model_cards.map((c: any) => (
            <div key={c.version} className="text-xs text-slate-300 space-y-1.5">
              <p className="font-bold text-white">{c.name} <span className="font-mono text-slate-500">{c.version}</span></p>
              <p>{c.algorithm}</p>
              <p className="text-slate-400">Target: {c.target}</p>
              <p className="text-slate-400">Training: {c.training_data}</p>
              <p className="text-slate-400">Hold-out R² {c.metrics?.r2_holdout} · MAE {c.metrics?.mae_holdout} points</p>
              <table className="w-full mt-2 text-[11px]">
                <thead className="text-slate-500"><tr><th className="text-left">Feature</th><th className="text-right">Weight</th><th className="text-left pl-3">Ideal</th></tr></thead>
                <tbody className="divide-y divide-slate-800">
                  {c.features.map((f: any) => <tr key={f.name}><td className="py-1">{f.label}</td><td className="text-right font-mono">{f.weight}</td><td className="pl-3 text-slate-400">{f.ideal}</td></tr>)}
                </tbody>
              </table>
            </div>
          ))}
        </div>
        {history.length > 1 && (
          <div className="mt-5 border-t border-slate-800 pt-4">
            <p className="text-[11px] font-bold text-slate-400 uppercase tracking-wider mb-2">Earlier reports for this paper</p>
            <div className="flex flex-wrap gap-2">
              {history.map(h => (
                <button key={h.id} onClick={() => navigate(`/moderator/shap-reports/${h.id}`)}
                        className={`px-2.5 py-1 rounded-lg text-[11px] font-mono border ${String(h.id) === reportId ? 'border-teal-500 text-teal-300' : 'border-slate-700 text-slate-300 hover:bg-slate-800'}`}>
                  #{h.id} · rev v{h.revision_version ?? '–'} · {h.predicted_score?.toFixed(1)}
                </button>
              ))}
            </div>
          </div>
        )}
      </Card>

      {/* Last: comments that go back to the faculty for corrections */}
      <SendCorrectionsPanel reportId={Number(reportId)} paperId={rep.paper.id} paperStatus={rep.paper.status}
                            questions={rep.question_explanations} />
    </div>
  );
};
