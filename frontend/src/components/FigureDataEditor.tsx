import React, { useEffect, useMemo, useState } from 'react';
import { apiClient } from '../api/client';
import { Question } from '../types';
import { Loader2, Save, Workflow, Table2, Network, BarChart3, LineChart, ScatterChart } from 'lucide-react';

/**
 * Editable figure: the diagram is drawn from structured data (steps, table rows, nodes and edges,
 * data points), so faculty change the data and the drawing follows. Used to edit a generated
 * figure or to add a new figure to any question.
 */
type FigType = 'flow' | 'table' | 'graph' | 'bar' | 'line' | 'scatter';

const TYPES: { id: FigType; label: string; icon: any; help: string }[] = [
  { id: 'flow', label: 'Block / flow diagram', icon: Workflow, help: 'One block per line, in order. Write a single letter (P, Q) for a block the student must identify.' },
  { id: 'table', label: 'Table / matrix', icon: Table2, help: 'Rows: one per line, values separated by commas.' },
  { id: 'graph', label: 'Graph / network', icon: Network, help: 'Edges: one per line as  A - B : 4  (weight optional). Nodes are taken from the edges.' },
  { id: 'bar', label: 'Bar chart', icon: BarChart3, help: 'One bar per line as  label : value' },
  { id: 'line', label: 'Line graph', icon: LineChart, help: 'One series per line as  name : x1,y1 ; x2,y2 ; ...' },
  { id: 'scatter', label: 'Scatter plot', icon: ScatterChart, help: 'One point per line as  x, y' },
];

const fmtNum = (v: any) => (v === null || v === undefined ? '' : String(v));

/** spec -> editable text fields */
const toFields = (spec: any) => {
  const t: FigType = spec?.type || 'flow';
  const f: Record<string, string> = { title: spec?.title || '', main: '', columns: '', x_label: spec?.x_label || 'x', y_label: spec?.y_label || 'y', directed: spec?.directed ? '1' : '' };
  if (t === 'flow') f.main = (spec?.steps || []).join('\n');
  if (t === 'table') {
    f.columns = (spec?.columns || []).join(', ');
    f.main = (spec?.rows || []).map((r: any[]) => r.join(', ')).join('\n');
  }
  if (t === 'graph') {
    const used = new Set<string>();
    const lines = (spec?.edges || []).map((e: any) => {
      used.add(e.from); used.add(e.to);
      return `${e.from} - ${e.to}${e.weight !== null && e.weight !== undefined && e.weight !== '' ? ` : ${e.weight}` : ''}`;
    });
    (spec?.nodes || []).forEach((n: string) => { if (!used.has(n)) lines.push(n); });
    f.main = lines.join('\n');
  }
  if (t === 'bar') f.main = (spec?.labels || []).map((l: string, i: number) => `${l} : ${fmtNum(spec.values?.[i])}`).join('\n');
  if (t === 'scatter') f.main = (spec?.points || []).map((p: number[]) => `${p[0]}, ${p[1]}`).join('\n');
  if (t === 'line') f.main = (spec?.series || []).map((s: any) => `${s.name || 'series'} : ${(s.points || []).map((p: number[]) => `${p[0]},${p[1]}`).join(' ; ')}`).join('\n');
  return { type: t, fields: f };
};

/** editable text fields -> spec */
const toSpec = (type: FigType, f: Record<string, string>) => {
  const lines = f.main.split('\n').map((l) => l.trim()).filter(Boolean);
  const base: any = { type, title: f.title };
  if (type === 'flow') return { ...base, steps: lines };
  if (type === 'table') return { ...base, columns: f.columns.split(',').map((c) => c.trim()).filter(Boolean), rows: lines.map((l) => l.split(',').map((c) => c.trim())) };
  if (type === 'graph') {
    const nodes: string[] = [];
    const add = (n: string) => { if (n && !nodes.includes(n)) nodes.push(n); };
    const edges: any[] = [];
    lines.forEach((l) => {
      const m = /^(.+?)\s*-+>?\s*(.+?)(?:\s*:\s*(-?[\d.]+))?$/.exec(l);
      if (m && l.includes('-')) {
        add(m[1].trim()); add(m[2].trim());
        edges.push({ from: m[1].trim(), to: m[2].trim(), weight: m[3] !== undefined ? Number(m[3]) : null });
      } else add(l);
    });
    return { ...base, nodes, edges, directed: !!f.directed };
  }
  if (type === 'bar') {
    const pairs = lines.map((l) => l.split(':')).filter((p) => p.length >= 2);
    return { ...base, labels: pairs.map((p) => p[0].trim()), values: pairs.map((p) => Number(p[1]) || 0), y_label: f.y_label };
  }
  if (type === 'scatter') return { ...base, x_label: f.x_label, y_label: f.y_label, points: lines.map((l) => l.split(/[,\s]+/).map(Number)).filter((p) => p.length >= 2 && !p.some(isNaN)) };
  return {
    ...base, x_label: f.x_label, y_label: f.y_label,
    series: lines.map((l) => {
      const [name, pts] = l.includes(':') ? [l.slice(0, l.indexOf(':')), l.slice(l.indexOf(':') + 1)] : ['series', l];
      return { name: name.trim(), points: pts.split(';').map((p) => p.split(',').map(Number)).filter((p) => p.length >= 2 && !p.some(isNaN)) };
    }),
  };
};

const STARTERS: Record<FigType, any> = {
  flow: { type: 'flow', title: 'Processing pipeline', steps: ['Input', 'Stage 1', 'P', 'Stage 3', 'Output'] },
  table: { type: 'table', title: 'Given data', columns: ['Process', 'Arrival', 'Burst'], rows: [['P1', 0, 5], ['P2', 1, 3], ['P3', 2, 8]] },
  graph: { type: 'graph', title: 'Network', directed: false, nodes: ['A', 'B', 'C', 'D'], edges: [{ from: 'A', to: 'B', weight: 4 }, { from: 'B', to: 'C', weight: 2 }, { from: 'A', to: 'D', weight: 7 }, { from: 'C', to: 'D', weight: 1 }] },
  bar: { type: 'bar', title: 'Histogram', labels: ['r0', 'r1', 'r2', 'r3'], values: [5, 9, 3, 7], y_label: 'Count' },
  line: { type: 'line', title: 'Training curves', x_label: 'Epoch', y_label: 'Loss', series: [{ name: 'train', points: [[1, 0.9], [2, 0.6], [3, 0.4]] }, { name: 'validation', points: [[1, 0.95], [2, 0.7], [3, 0.65]] }] },
  scatter: { type: 'scatter', title: 'Data', x_label: 'x', y_label: 'y', points: [[1, 2], [2, 3.9], [3, 6.1], [4, 8]] },
};

export const FigureDataEditor: React.FC<{ question: Question; onSaved: (q: Question) => void; onCancel: () => void }> = ({ question, onSaved, onCancel }) => {
  const initial = useMemo(() => {
    try { if (question.figure_json) return toFields(JSON.parse(question.figure_json)); } catch { /* ignore */ }
    return toFields(STARTERS.flow);
  }, [question.id]);
  const [type, setType] = useState<FigType>(initial.type);
  const [fields, setFields] = useState<Record<string, string>>(initial.fields);
  const [caption, setCaption] = useState(question.diagram_caption || '');
  const [svg, setSvg] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const spec = useMemo(() => toSpec(type, fields), [type, fields]);

  useEffect(() => {
    const t = setTimeout(() => {
      apiClient.previewFigure(spec)
        .then((r) => { setSvg(r.data.svg); setError(''); })
        .catch((e) => { setSvg(''); setError(e.response?.data?.detail || 'This figure cannot be drawn yet.'); });
    }, 300);
    return () => clearTimeout(t);
  }, [JSON.stringify(spec)]);

  const switchType = (t: FigType) => {
    setType(t);
    setFields(toFields(STARTERS[t]).fields);
  };

  const save = async () => {
    setBusy(true);
    setError('');
    try {
      const res = await apiClient.saveQuestionFigure(question.id, { figure: spec, caption: caption || `Figure: ${spec.title || 'Question figure'}` });
      onSaved(res.data);
    } catch (e: any) {
      setError(e.response?.data?.detail || 'Failed to save the figure.');
    } finally {
      setBusy(false);
    }
  };

  const info = TYPES.find((t) => t.id === type)!;
  const set = (k: string, v: string) => setFields((f) => ({ ...f, [k]: v }));
  const inputCls = 'w-full text-xs px-3 py-2 bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-1 focus:ring-indigo-500';

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
        {TYPES.map((t) => (
          <button key={t.id} type="button" onClick={() => switchType(t.id)}
                  className={`p-2 rounded-xl border text-left text-[11px] font-bold flex flex-col gap-1 ${type === t.id ? 'bg-indigo-50 border-indigo-500 text-indigo-900 ring-2 ring-indigo-200' : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'}`}>
            <t.icon className="w-4 h-4 text-indigo-600" />{t.label}
          </button>
        ))}
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="space-y-2">
          <div>
            <label className="block text-[11px] font-bold text-slate-700 mb-1">Figure title</label>
            <input className={inputCls} value={fields.title} onChange={(e) => set('title', e.target.value)} />
          </div>
          {type === 'table' && (
            <div>
              <label className="block text-[11px] font-bold text-slate-700 mb-1">Column headings (comma separated, optional)</label>
              <input className={inputCls} value={fields.columns} onChange={(e) => set('columns', e.target.value)} />
            </div>
          )}
          {(type === 'scatter' || type === 'line') && (
            <div className="grid grid-cols-2 gap-2">
              <input className={inputCls} value={fields.x_label} onChange={(e) => set('x_label', e.target.value)} placeholder="x-axis label" />
              <input className={inputCls} value={fields.y_label} onChange={(e) => set('y_label', e.target.value)} placeholder="y-axis label" />
            </div>
          )}
          {type === 'bar' && <input className={inputCls} value={fields.y_label} onChange={(e) => set('y_label', e.target.value)} placeholder="value axis label" />}
          <div>
            <label className="block text-[11px] font-bold text-slate-700 mb-1">Figure data</label>
            <textarea rows={9} className={`${inputCls} font-mono`} value={fields.main} onChange={(e) => set('main', e.target.value)} />
            <p className="text-[10px] text-slate-500 mt-1">{info.help}</p>
          </div>
          {type === 'graph' && (
            <label className="flex items-center gap-2 text-[11px] text-slate-700">
              <input type="checkbox" checked={!!fields.directed} onChange={(e) => set('directed', e.target.checked ? '1' : '')} /> Directed edges (arrows)
            </label>
          )}
          <div>
            <label className="block text-[11px] font-bold text-slate-700 mb-1">Caption printed under the figure</label>
            <input className={inputCls} value={caption} onChange={(e) => setCaption(e.target.value)} placeholder="Figure 1: ..." />
          </div>
        </div>
        <div>
          <label className="block text-[11px] font-bold text-slate-700 mb-1">Live preview</label>
          <div className="p-3 bg-white border border-slate-200 rounded-2xl min-h-[240px] flex items-center justify-center overflow-x-auto">
            {svg ? <div className="w-full" dangerouslySetInnerHTML={{ __html: svg }} /> : <p className="text-xs text-slate-400">{error || 'Drawing...'}</p>}
          </div>
          {error && svg === '' && <p className="text-[11px] text-rose-600 mt-1">{error}</p>}
        </div>
      </div>
      <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
        <button type="button" onClick={onCancel} className="px-4 py-2 text-xs font-bold text-slate-600 hover:bg-slate-100 rounded-xl">Cancel</button>
        <button type="button" onClick={save} disabled={busy || !svg}
                className="px-5 py-2 text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 rounded-xl flex items-center gap-1.5 disabled:opacity-50">
          {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />} Save figure to question
        </button>
      </div>
    </div>
  );
};
