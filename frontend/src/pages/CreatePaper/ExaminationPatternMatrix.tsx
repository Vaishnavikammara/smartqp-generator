import React, { useState, useEffect } from 'react';
import {
  Table, Plus, Trash2, Save, RotateCcw, Award, CheckCircle2,
  AlertCircle, Sparkles, Layers, Check, Edit2, Info
} from 'lucide-react';
import { ExaminationPattern, ExaminationPatternRow } from '../../types';
import { apiClient } from '../../api/client';

export const DEFAULT_ASSESSMENT_COLUMNS = ['CA1', 'Mid Term', 'CA2', 'CA3', 'End Term'];

export const DEFAULT_ASSESSMENT_MODULE_MAPPING: Record<string, number[] | 'all'> = {
  'CA1': [1],
  'Mid Term': [1, 2],
  'CA2': [3],
  'CA3': [4],
  'End Term': 'all',
};

export const DEFAULT_CO_MARKS_5: Record<string, Record<string, number>> = {
  'CO1': { 'CA1': 15, 'Mid Term': 25, 'CA2': 0, 'CA3': 0, 'End Term': 15 },
  'CO2': { 'CA1': 0, 'Mid Term': 25, 'CA2': 0, 'CA3': 0, 'End Term': 15 },
  'CO3': { 'CA1': 0, 'Mid Term': 0, 'CA2': 15, 'CA3': 0, 'End Term': 20 },
  'CO4': { 'CA1': 0, 'Mid Term': 0, 'CA2': 0, 'CA3': 20, 'End Term': 20 },
  'CO5': { 'CA1': 0, 'Mid Term': 0, 'CA2': 0, 'CA3': 0, 'End Term': 30 },
};

export const DEFAULT_CO_MARKS_4: Record<string, Record<string, number>> = {
  'CO1': { 'CA1': 15, 'Mid Term': 25, 'CA2': 0, 'CA3': 0, 'End Term': 15 },
  'CO2': { 'CA1': 0, 'Mid Term': 25, 'CA2': 0, 'CA3': 0, 'End Term': 25 },
  'CO3': { 'CA1': 0, 'Mid Term': 0, 'CA2': 15, 'CA3': 0, 'End Term': 30 },
  'CO4': { 'CA1': 0, 'Mid Term': 0, 'CA2': 0, 'CA3': 20, 'End Term': 30 },
};

export const DEFAULT_CO_DESCRIPTIONS = [
  'Demonstrate fundamental principles and theoretical concepts.',
  'Apply computational methods and system architectures to solve problems.',
  'Analyze system constraints and evaluate technical solutions.',
  'Design and synthesize optimized components meeting institutional standards.',
  'Evaluate complex problems and formulate innovative engineering solutions.',
  'Synthesize advanced methodologies and produce novel implementations.',
  'Assess strategic impacts and drive continuous process improvements.',
];

export const generateDynamicCOMarks = (numCOs: number): Record<string, Record<string, number>> => {
  if (numCOs === 5) return DEFAULT_CO_MARKS_5;
  if (numCOs === 4) return DEFAULT_CO_MARKS_4;

  const base = Math.floor(100 / (numCOs || 1));
  const rem = 100 % (numCOs || 1);
  const endTermVals = Array.from({ length: numCOs }, (_, i) => base + (i >= numCOs - rem ? 1 : 0));

  const res: Record<string, Record<string, number>> = {};
  for (let i = 0; i < numCOs; i++) {
    const coKey = `CO${i + 1}`;
    const ca1Val = i === 0 ? 15 : 0;
    const midVal = (i === 0 || i === 1) && numCOs >= 2 ? 25 : (i === 0 && numCOs === 1 ? 50 : 0);
    const ca2Idx = Math.min(2, numCOs - 1);
    const ca2Val = i === ca2Idx ? 15 : 0;
    const ca3Idx = Math.min(3, numCOs - 1);
    const ca3Val = i === ca3Idx ? 20 : 0;
    const endVal = endTermVals[i];

    res[coKey] = {
      'CA1': ca1Val,
      'Mid Term': midVal,
      'CA2': ca2Val,
      'CA3': ca3Val,
      'End Term': endVal,
    };
  }
  return res;
};

export const getPatternForModuleCount = (
  moduleCount: number,
  availableCOs?: { code: string; description: string }[]
): ExaminationPattern => {
  const targetCount = moduleCount > 0 ? moduleCount : (availableCOs?.length || 5);
  const coMarks = generateDynamicCOMarks(targetCount);

  const rows: ExaminationPatternRow[] = [];
  for (let i = 0; i < targetCount; i++) {
    const code = `CO${i + 1}`;
    let desc = availableCOs?.[i]?.description || '';
    if (!desc) {
      desc = DEFAULT_CO_DESCRIPTIONS[i % DEFAULT_CO_DESCRIPTIONS.length];
    }
    const defaultMarks = coMarks[code] || {};
    const marks: Record<string, number> = {};
    DEFAULT_ASSESSMENT_COLUMNS.forEach((col) => {
      marks[col] = defaultMarks[col] || 0;
    });
    rows.push({
      co_code: code,
      co_name: desc,
      marks,
    });
  }

  const mapping: Record<string, number[] | 'all'> = {
    'CA1': [1],
    'Mid Term': targetCount >= 2 ? [1, 2] : [1],
    'CA2': targetCount >= 3 ? [3] : [targetCount],
    'CA3': targetCount >= 4 ? [4] : [targetCount],
    'End Term': 'all',
  };

  return {
    assessment_columns: DEFAULT_ASSESSMENT_COLUMNS,
    assessment_module_mapping: mapping,
    rows,
  };
};

/** The End Term (end-semester) examination is always out of 100 marks, for every course. */
export const END_TERM_TOTAL = 100;
export const isEndTerm = (col: string) => /end[\s-]*(term|sem)/i.test(col || '');

/** Rescales the End Term column so the CO marks add up to exactly 100 (keeps each CO's share). */
export const normalizeEndTerm = (pattern: ExaminationPattern): ExaminationPattern => {
  const col = pattern.assessment_columns.find(isEndTerm);
  if (!col || !pattern.rows.length) return pattern;
  const vals = pattern.rows.map((r) => Math.max(0, Number(r.marks[col]) || 0));
  const total = vals.reduce((a, b) => a + b, 0);
  if (total === END_TERM_TOTAL) return pattern;
  let next: number[];
  if (total <= 0) {
    const n = pattern.rows.length;
    next = pattern.rows.map((_, i) => Math.floor(END_TERM_TOTAL / n) + (i >= n - (END_TERM_TOTAL % n) ? 1 : 0));
  } else {
    next = vals.map((v) => Math.floor((v * END_TERM_TOTAL) / total));
    let rem = END_TERM_TOTAL - next.reduce((a, b) => a + b, 0);
    const order = vals.map((v, i) => [((v * END_TERM_TOTAL) / total) - next[i], i] as [number, number]).sort((a, b) => b[0] - a[0]);
    for (let k = 0; rem > 0; k = (k + 1) % order.length, rem--) next[order[k][1]] += 1;
  }
  return { ...pattern, rows: pattern.rows.map((r, i) => ({ ...r, marks: { ...r.marks, [col]: next[i] } })) };
};

export const INITIAL_DEFAULT_PATTERN: ExaminationPattern = getPatternForModuleCount(5);

const LEVEL_NAMES: Record<string, string> = { L1: 'Remember', L2: 'Understand', L3: 'Apply', L4: 'Analyse' };
const LEVEL_COLORS: Record<string, string> = {
  L1: 'bg-blue-100 text-blue-800 border-blue-200',
  L2: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  L3: 'bg-amber-100 text-amber-800 border-amber-200',
  L4: 'bg-purple-100 text-purple-800 border-purple-200',
};

/** Fallback when the CO statement is not available: by CO position, between L2 and L4 (papers stop at L4). */
export const getCumulativeBloomLabel = (coCode: string, extracted?: string): { label: string; detail: string; badgeColor: string } => {
  let lvl = extracted;
  if (!lvl) {
    const m = coCode.match(/CO\s*(\d+)/i);
    const k = m ? parseInt(m[1], 10) : 2;
    lvl = `L${Math.min(Math.max(k, 2), 4)}`;
  }
  const n = parseInt(lvl.slice(1), 10);
  return {
    label: n === 1 ? 'L1' : `L1–${lvl}`,
    detail: `${Array.from({ length: n }, (_, i) => LEVEL_NAMES[`L${i + 1}`]).join(', ')}`,
    badgeColor: LEVEL_COLORS[lvl] || LEVEL_COLORS.L2,
  };
};

interface Props {
  subjectId?: number | null;
  moduleCount?: number;
  selectedAssessment: string;
  onSelectAssessment: (assessment: string, totalMarks: number, coMarks: Record<string, number>) => void;
  availableCOs?: { code: string; description: string }[];
  onPatternChange?: (pattern: ExaminationPattern) => void;
  onCOsChange?: (cos: { code: string; description: string }[]) => void;
}

export const ExaminationPatternMatrix: React.FC<Props> = ({
  subjectId,
  moduleCount,
  selectedAssessment,
  onSelectAssessment,
  availableCOs = [],
  onPatternChange,
  onCOsChange,
}) => {
  const effectiveModuleCount = (moduleCount && moduleCount > 0)
    ? moduleCount
    : (availableCOs && availableCOs.length > 0 ? availableCOs.length : 5);

  const [pattern, setPattern] = useState<ExaminationPattern>(() =>
    getPatternForModuleCount(effectiveModuleCount, availableCOs)
  );
  const [saving, setSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [newColName, setNewColName] = useState('');
  const [showAddCol, setShowAddCol] = useState(false);

  // Sync if moduleCount changes externally (e.g. subject syllabus loaded or changed)
  useEffect(() => {
    if (!moduleCount || moduleCount <= 0) return;
    setPattern((prev) => {
      const isWrongCount = prev.rows.length !== moduleCount;
      if (isWrongCount) {
        const fresh = getPatternForModuleCount(moduleCount, availableCOs);
        if (onPatternChange) onPatternChange(fresh);
        return fresh;
      }
      return normalizeEndTerm(prev);
    });
  }, [moduleCount]);

  // Load from DB if subjectId is provided
  useEffect(() => {
    if (!subjectId) return;
    apiClient
      .getExaminationPattern(subjectId)
      .then((res) => {
        if (res.data && res.data.examination_pattern && res.data.examination_pattern.rows?.length > 0) {
          // saved patterns from older versions may have End Term != 100: rescale to 100
          const loaded: ExaminationPattern = normalizeEndTerm(res.data.examination_pattern);
          const isMismatched = effectiveModuleCount > 0 && loaded.rows.length !== effectiveModuleCount;
          if (isMismatched) {
            const fresh = getPatternForModuleCount(effectiveModuleCount, availableCOs);
            setPattern(fresh);
            if (onPatternChange) onPatternChange(fresh);
          } else {
            setPattern(loaded);
            if (onPatternChange) onPatternChange(loaded);
          }
        }
      })
      .catch((err) => {
        console.warn('Could not load examination pattern, using defaults:', err);
      });
  }, [subjectId, effectiveModuleCount]);

  // Sync if availableCOs change from external edits
  useEffect(() => {
    if (!availableCOs || availableCOs.length === 0) return;
    setPattern((prev) => {
      const existingMap = new Map(prev.rows.map((r) => [r.co_code.toUpperCase(), r]));
      const defPattern = getPatternForModuleCount(effectiveModuleCount, availableCOs);
      const defMap = new Map(defPattern.rows.map((r) => [r.co_code.toUpperCase(), r]));

      const newRows: ExaminationPatternRow[] = availableCOs.map((co) => {
        const codeUpper = co.code.toUpperCase();
        if (existingMap.has(codeUpper)) {
          const old = existingMap.get(codeUpper)!;
          return { ...old, co_name: co.description || old.co_name };
        }
        const defaultMarks = defMap.get(codeUpper)?.marks || {};
        const marks: Record<string, number> = {};
        prev.assessment_columns.forEach((col) => {
          marks[col] = defaultMarks[col] || 0;
        });
        return {
          co_code: co.code,
          co_name: co.description,
          marks,
        };
      });

      return { ...prev, rows: newRows };
    });
  }, [availableCOs, effectiveModuleCount]);

  // Calculate column totals
  const getColumnTotal = (col: string): number => {
    return pattern.rows.reduce((sum, r) => sum + (Number(r.marks[col]) || 0), 0);
  };

  // Calculate row total
  const getRowTotal = (row: ExaminationPatternRow): number => {
    return pattern.assessment_columns.reduce((sum, col) => sum + (Number(row.marks[col]) || 0), 0);
  };

  // Notify parent whenever pattern or selected assessment changes
  useEffect(() => {
    const colTotal = getColumnTotal(selectedAssessment);
    const coMarks: Record<string, number> = {};
    pattern.rows.forEach((r) => {
      const m = Number(r.marks[selectedAssessment]) || 0;
      if (m > 0) {
        coMarks[r.co_code] = m;
      }
    });
    onSelectAssessment(selectedAssessment, colTotal, coMarks);
    if (onPatternChange) onPatternChange(pattern);
  }, [pattern, selectedAssessment]);

  // Handle cell edit
  const handleCellChange = (rowIndex: number, col: string, valStr: string) => {
    const val = Math.max(0, parseInt(valStr, 10) || 0);
    setPattern((prev) => {
      const updatedRows = [...prev.rows];
      updatedRows[rowIndex] = {
        ...updatedRows[rowIndex],
        marks: {
          ...updatedRows[rowIndex].marks,
          [col]: val,
        },
      };
      return { ...prev, rows: updatedRows };
    });
  };

  // Handle CO code or description edit
  const handleRowMetaChange = (rowIndex: number, field: 'co_code' | 'co_name', val: string) => {
    setPattern((prev) => {
      const updatedRows = [...prev.rows];
      updatedRows[rowIndex] = {
        ...updatedRows[rowIndex],
        [field]: val,
      };
      // Propagate CO changes to parent
      if (onCOsChange) {
        onCOsChange(updatedRows.map((r) => ({ code: r.co_code, description: r.co_name || '' })));
      }
      return { ...prev, rows: updatedRows };
    });
  };

  // Add new CO row
  const handleAddCORow = () => {
    setPattern((prev) => {
      const nextNum = prev.rows.length + 1;
      const code = `CO${nextNum}`;
      const marks: Record<string, number> = {};
      prev.assessment_columns.forEach((col) => {
        marks[col] = 0;
      });
      const newRow: ExaminationPatternRow = {
        co_code: code,
        co_name: `Course Outcome ${nextNum} description`,
        marks,
      };
      const updated = { ...prev, rows: [...prev.rows, newRow] };
      if (onCOsChange) {
        onCOsChange(updated.rows.map((r) => ({ code: r.co_code, description: r.co_name || '' })));
      }
      return updated;
    });
  };

  // Delete CO row
  const handleDeleteCORow = (rowIndex: number) => {
    if (pattern.rows.length <= 1) return;
    setPattern((prev) => {
      const updatedRows = prev.rows.filter((_, idx) => idx !== rowIndex);
      const updated = { ...prev, rows: updatedRows };
      if (onCOsChange) {
        onCOsChange(updated.rows.map((r) => ({ code: r.co_code, description: r.co_name || '' })));
      }
      return updated;
    });
  };

  // Add new Assessment Column
  const handleAddAssessmentColumn = () => {
    const col = newColName.trim();
    if (!col || pattern.assessment_columns.includes(col)) return;
    setPattern((prev) => {
      const updatedCols = [...prev.assessment_columns, col];
      const updatedRows = prev.rows.map((r) => ({
        ...r,
        marks: { ...r.marks, [col]: 0 },
      }));
      return { assessment_columns: updatedCols, rows: updatedRows };
    });
    setNewColName('');
    setShowAddCol(false);
  };

  // Delete Assessment Column
  const handleDeleteAssessmentColumn = (col: string) => {
    if (pattern.assessment_columns.length <= 1) return;
    setPattern((prev) => {
      const updatedCols = prev.assessment_columns.filter((c) => c !== col);
      const updatedRows = prev.rows.map((r) => {
        const copy = { ...r.marks };
        delete copy[col];
        return { ...r, marks: copy };
      });
      return { assessment_columns: updatedCols, rows: updatedRows };
    });
    if (selectedAssessment === col) {
      const remaining = pattern.assessment_columns.filter((c) => c !== col);
      if (remaining.length > 0) {
        onSelectAssessment(remaining[0], getColumnTotal(remaining[0]), {});
      }
    }
  };

  // Reset to default
  const handleResetToDefault = () => {
    const def = getPatternForModuleCount(effectiveModuleCount, availableCOs);
    setPattern(def);
    if (onCOsChange) {
      onCOsChange(def.rows.map((r) => ({ code: r.co_code, description: r.co_name || '' })));
    }
    if (onPatternChange) {
      onPatternChange(def);
    }
  };

  // Save to DB
  const handleSaveToDatabase = async () => {
    if (!subjectId) {
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 2500);
      return;
    }
    setSaving(true);
    try {
      await apiClient.saveExaminationPattern(subjectId, pattern);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 2500);
    } catch (err) {
      console.error('Error saving pattern to database', err);
      alert('Could not save pattern to database. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  // Bloom level of every CO, extracted from its statement's action verb (faculty's verb table)
  const [coLevels, setCoLevels] = useState<Record<string, { level: string; name: string; from_verb: string | null; source?: string }>>({});
  // The course plan's own "Blooms Cognitive Level" column wins; the statement's verb is used only when it is missing.
  const planLevel = (code: string): string | undefined => {
    const hit: any = (availableCOs as any[]).find((c) => String(c.code || '').toUpperCase().replace(/\s/g, '') === code.toUpperCase().replace(/\s/g, ''));
    return hit?.bloom_level || undefined;
  };
  useEffect(() => {
    const rows = pattern.rows.map((r) => ({ code: r.co_code, description: r.co_name || '', bloom_level: planLevel(r.co_code) }));
    if (!rows.length) return;
    const t = setTimeout(() => {
      apiClient.coBloomLevels(rows)
        .then((res) => setCoLevels(Object.fromEntries(res.data.levels.map((l) => [l.code, l]))))
        .catch(() => undefined);
    }, 350);
    return () => clearTimeout(t);
  }, [pattern.rows.map((r) => `${r.co_code}|${r.co_name}|${planLevel(r.co_code) || ''}`).join('~')]);

  const activeColTotal = getColumnTotal(selectedAssessment);

  return (
    <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-5">
      {/* Header & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-slate-100 gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Layers className="w-5 h-5 text-indigo-600" />
            <h3 className="text-base font-bold text-slate-900">
              Examination Pattern & CO-Wise Marks Allocation
            </h3>
            <span className="text-[10px] font-bold px-2.5 py-0.5 bg-indigo-50 text-indigo-700 border border-indigo-200/70 rounded-full">
              Cumulative Bloom's Mapping
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Editable curriculum matrix. Select an assessment type to automatically set total marks and CO-wise distribution for question paper generation.
          </p>
          <div className="flex flex-wrap items-center gap-2 mt-2">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-800 text-xs font-bold">
              <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
              <span>
                {effectiveModuleCount === 4
                  ? 'Detected 4 Syllabus Modules • 4-Course Outcome (CO1–CO4) Pattern Active'
                  : effectiveModuleCount === 5
                  ? 'Detected 5 Syllabus Modules • 5-Course Outcome (CO1–CO5) Pattern Active'
                  : `Detected ${effectiveModuleCount} Syllabus Modules • Dynamic ${effectiveModuleCount}-CO Pattern Active`}
              </span>
            </div>
            <span className="text-[11px] text-slate-500 font-medium">
              (Auto-detected from subject syllabus • fully editable)
            </span>
          </div>
        </div>

        {/* Action Buttons: Save & Reset */}
        <div className="flex items-center gap-2 self-end sm:self-auto shrink-0">
          <button
            type="button"
            onClick={handleResetToDefault}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 rounded-xl transition"
            title="Reset matrix to default institutional continuous assessment values"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Reset
          </button>
          <button
            type="button"
            onClick={handleSaveToDatabase}
            disabled={saving}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-bold rounded-xl transition shadow-xs ${
              saveSuccess
                ? 'bg-emerald-600 text-white'
                : 'bg-indigo-600 hover:bg-indigo-700 text-white'
            }`}
          >
            {saveSuccess ? (
              <>
                <Check className="w-3.5 h-3.5 stroke-[3]" /> Saved!
              </>
            ) : (
              <>
                <Save className="w-3.5 h-3.5" /> Save Pattern
              </>
            )}
          </button>
        </div>
      </div>

      {/* Assessment Selector Ribbon */}
      <div className="space-y-2">
        <label className="text-[11px] font-bold text-slate-600 uppercase tracking-wider block">
          Select Active Assessment Type:
        </label>
        <div className="flex flex-wrap items-center gap-2">
          {pattern.assessment_columns.map((col) => {
            const isSelected = selectedAssessment.toLowerCase() === col.toLowerCase();
            const colTotal = getColumnTotal(col);
            return (
              <button
                key={col}
                type="button"
                onClick={() => onSelectAssessment(col, colTotal, {})}
                className={`group relative px-4 py-2.5 rounded-2xl text-xs font-bold border transition flex items-center gap-2 ${
                  isSelected
                    ? 'bg-indigo-600 text-white border-indigo-600 shadow-md shadow-indigo-100 ring-2 ring-indigo-200'
                    : 'bg-slate-50 hover:bg-white text-slate-700 border-slate-200/90 hover:border-indigo-300'
                }`}
              >
                <span>{col}</span>
                <span
                  className={`text-[11px] font-extrabold px-2 py-0.5 rounded-full ${
                    isSelected
                      ? 'bg-white/20 text-white'
                      : 'bg-slate-200 text-slate-800 group-hover:bg-indigo-50 group-hover:text-indigo-700'
                  }`}
                >
                  {colTotal}M
                </span>
                {isSelected && (
                  <span className="w-2 h-2 rounded-full bg-emerald-400 absolute top-1.5 right-1.5" />
                )}
              </button>
            );
          })}

          {showAddCol ? (
            <div className="flex items-center gap-1.5 p-1 bg-slate-50 border border-slate-300 rounded-xl">
              <input
                type="text"
                placeholder="Column Name"
                value={newColName}
                onChange={(e) => setNewColName(e.target.value)}
                className="w-28 text-xs px-2 py-1 bg-white border border-slate-200 rounded-lg"
              />
              <button
                type="button"
                onClick={handleAddAssessmentColumn}
                className="px-2 py-1 text-xs bg-indigo-600 text-white font-bold rounded-lg"
              >
                Add
              </button>
              <button
                type="button"
                onClick={() => setShowAddCol(false)}
                className="px-1.5 py-1 text-xs text-slate-400 hover:text-slate-600"
              >
                ✕
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setShowAddCol(true)}
              className="inline-flex items-center gap-1 px-3 py-2 text-xs font-semibold text-indigo-700 bg-indigo-50/70 hover:bg-indigo-100/70 border border-indigo-200 rounded-2xl transition"
            >
              <Plus className="w-3.5 h-3.5" /> Add Assessment
            </button>
          )}
        </div>
      </div>

      {/* Active Assessment Summary Banner */}
      <div className="p-3.5 bg-indigo-50/60 border border-indigo-100 rounded-2xl flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <Award className="w-5 h-5 text-indigo-600 shrink-0" />
          <div className="text-xs text-indigo-950">
            <span className="font-bold">Active Assessment: </span>
            <span className="font-extrabold text-indigo-600">{selectedAssessment}</span>
            <span className="mx-1 text-slate-400">|</span>
            <span className="font-bold">Total Marks: </span>
            <span className="font-extrabold text-indigo-700">{activeColTotal} Marks</span>
            <span className="mx-1 text-slate-400">|</span>
            <span>Questions will generate <b>only</b> for COs allocated in this column.</span>
          </div>
        </div>
        <div className="text-[11px] font-semibold text-slate-500 shrink-0 self-end sm:self-auto">
          {pattern.rows.filter((r) => Number(r.marks[selectedAssessment]) > 0).length} of {pattern.rows.length} COs Active
        </div>
      </div>

      {pattern.assessment_columns.filter(isEndTerm).map((col) => getColumnTotal(col) !== END_TERM_TOTAL && (
        <div key={col} className="p-3 bg-rose-50 border border-rose-200 rounded-2xl text-xs font-semibold text-rose-700 flex flex-wrap items-center justify-between gap-2">
          <span className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            {col} must total {END_TERM_TOTAL} marks for every course (now {getColumnTotal(col)}M). Adjust the CO marks in the {col} column.
          </span>
          <button type="button" onClick={() => setPattern((prev) => normalizeEndTerm(prev))}
            className="px-2.5 py-1 rounded-lg bg-white border border-rose-300 text-rose-700 hover:bg-rose-100">
            Scale to {END_TERM_TOTAL}
          </button>
        </div>
      ))}

      {/* The Matrix Table */}
      <div className="overflow-x-auto rounded-2xl border border-slate-200 shadow-2xs">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50/90 text-slate-700 font-bold border-b border-slate-200 uppercase tracking-wider text-[11px]">
            <tr>
              <th className="py-3 px-3 w-28">CO Code</th>
              <th className="py-3 px-3 min-w-[200px]">Course Outcome Description</th>
              <th className="py-3 px-3 w-40 text-center">Bloom's Taxonomy</th>
              {pattern.assessment_columns.map((col) => {
                const isSelected = selectedAssessment.toLowerCase() === col.toLowerCase();
                return (
                  <th
                    key={col}
                    className={`py-3 px-2 text-center min-w-[90px] transition ${
                      isSelected ? 'bg-indigo-100/70 text-indigo-900 border-x border-indigo-200' : ''
                    }`}
                  >
                    <div className="flex items-center justify-center gap-1">
                      <span>{col}</span>
                      {!DEFAULT_ASSESSMENT_COLUMNS.includes(col) && (
                        <button
                          type="button"
                          onClick={() => handleDeleteAssessmentColumn(col)}
                          className="text-slate-400 hover:text-rose-500 text-[10px]"
                          title="Remove column"
                        >
                          ✕
                        </button>
                      )}
                    </div>
                  </th>
                );
              })}
              <th className="py-3 px-3 text-right w-24">CO Total</th>
              <th className="py-3 px-2 text-center w-12">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {pattern.rows.map((row, rIdx) => {
              const extracted = coLevels[row.co_code.toUpperCase().replace(/\s/g, '')];
              const bloomInfo = getCumulativeBloomLabel(row.co_code, extracted?.level);
              const rowTotal = getRowTotal(row);
              const isCOActiveInSelected = Number(row.marks[selectedAssessment]) > 0;

              return (
                <tr
                  key={rIdx}
                  className={`hover:bg-slate-50/80 transition ${
                    isCOActiveInSelected ? 'bg-white' : 'bg-slate-50/30 opacity-80'
                  }`}
                >
                  {/* CO Code */}
                  <td className="py-2.5 px-3">
                    <input
                      type="text"
                      value={row.co_code}
                      onChange={(e) => handleRowMetaChange(rIdx, 'co_code', e.target.value.toUpperCase())}
                      className="w-20 px-2 py-1 text-xs font-mono font-bold bg-white border border-slate-200 rounded-lg text-slate-800 focus:ring-1 focus:ring-indigo-500"
                    />
                  </td>

                  {/* CO Description */}
                  <td className="py-2.5 px-3">
                    <input
                      type="text"
                      value={row.co_name || ''}
                      onChange={(e) => handleRowMetaChange(rIdx, 'co_name', e.target.value)}
                      placeholder="Enter outcome description..."
                      className="w-full px-2.5 py-1 text-xs bg-white border border-slate-200 rounded-lg text-slate-700 focus:ring-1 focus:ring-indigo-500"
                    />
                  </td>

                  {/* Cumulative Bloom's Level */}
                  <td className="py-2.5 px-3 text-center">
                    <span
                      className={`inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-bold border rounded-lg ${bloomInfo.badgeColor}`}
                      title={`Questions on ${row.co_code} may test: ${bloomInfo.detail}${extracted?.source === 'course_plan' ? ' (Bloom level given in the course plan)' : extracted?.from_verb ? ` (from the verb "${extracted.from_verb}" in the CO statement)` : ' (no action verb found: estimated from CO number)'}`}
                    >
                      <Sparkles className="w-3 h-3 shrink-0" />
                      <span>{bloomInfo.label}</span>
                      <span className="text-[10px] font-medium opacity-80">({extracted?.name || LEVEL_NAMES[bloomInfo.label.slice(-2)] || ''})</span>
                    </span>
                    <div className="text-[10px] text-slate-400 mt-0.5">
                      {extracted?.source === 'course_plan' ? 'from course plan' : extracted?.from_verb ? <>from “{extracted.from_verb}”</> : 'estimated'}
                    </div>
                  </td>

                  {/* Assessment Marks Cells */}
                  {pattern.assessment_columns.map((col) => {
                    const isSelected = selectedAssessment.toLowerCase() === col.toLowerCase();
                    const val = row.marks[col] !== undefined ? row.marks[col] : 0;
                    return (
                      <td
                        key={col}
                        className={`py-2 px-2 text-center transition ${
                          isSelected ? 'bg-indigo-50/40 border-x border-indigo-200' : ''
                        }`}
                      >
                        <input
                          type="number"
                          min="0"
                          max="150"
                          value={val === 0 ? '' : val}
                          placeholder="0"
                          onChange={(e) => handleCellChange(rIdx, col, e.target.value)}
                          className={`w-16 px-2 py-1 text-xs font-bold text-center border rounded-lg transition ${
                            val > 0
                              ? isSelected
                                ? 'bg-indigo-100 text-indigo-900 border-indigo-300 font-extrabold'
                                : 'bg-white text-slate-800 border-slate-300'
                              : 'bg-slate-50 text-slate-400 border-slate-200'
                          } focus:ring-1 focus:ring-indigo-500`}
                        />
                      </td>
                    );
                  })}

                  {/* Row Total */}
                  <td className="py-2.5 px-3 text-right font-extrabold text-slate-800">
                    {rowTotal}M
                  </td>

                  {/* Delete Row Button */}
                  <td className="py-2.5 px-2 text-center">
                    <button
                      type="button"
                      onClick={() => handleDeleteCORow(rIdx)}
                      disabled={pattern.rows.length <= 1}
                      className="p-1 text-slate-400 hover:text-rose-600 disabled:opacity-30 rounded-lg transition"
                      title="Delete CO row"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>

          {/* Footer Totals */}
          <tfoot className="bg-slate-100 font-extrabold border-t-2 border-slate-300 text-slate-900">
            <tr>
              <td colSpan={3} className="py-3 px-3 text-right text-slate-700">
                Assessment Total Marks:
              </td>
              {pattern.assessment_columns.map((col) => {
                const isSelected = selectedAssessment.toLowerCase() === col.toLowerCase();
                const total = getColumnTotal(col);
                return (
                  <td
                    key={col}
                    className={`py-3 px-2 text-center text-sm transition ${
                      isSelected
                        ? 'bg-indigo-600 text-white border-x border-indigo-700 shadow-inner'
                        : 'text-slate-800'
                    }`}
                  >
                    {total}M
                  </td>
                );
              })}
              <td className="py-3 px-3 text-right text-indigo-900 text-sm">
                {pattern.rows.reduce((sum, r) => sum + getRowTotal(r), 0)}M
              </td>
              <td></td>
            </tr>
          </tfoot>
        </table>
      </div>

      {/* Table Footer: Add CO Row & Instructions */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <button
          type="button"
          onClick={handleAddCORow}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-bold text-indigo-700 bg-indigo-50 hover:bg-indigo-100 border border-indigo-200 rounded-xl transition"
        >
          <Plus className="w-4 h-4" /> Add Course Outcome (CO Row)
        </button>

        <div className="flex items-center gap-2 text-[11px] text-slate-500">
          <Info className="w-3.5 h-3.5 text-indigo-500" />
          <span>
            <b>Bloom rule:</b> each CO's level comes from the verb in its statement; questions on a CO may test L1 up to that level (max L4). End Term is always {END_TERM_TOTAL} marks.
          </span>
        </div>
      </div>
    </div>
  );
};
