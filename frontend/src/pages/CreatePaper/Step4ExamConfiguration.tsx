import React, { useEffect, useState, useMemo } from 'react';
import { MarksCategoryConfig, SubPartSpec } from '../../types';
import { ModuleItem } from './Step3ModuleSelection';
import {
  Plus, Trash2, AlertTriangle, CheckCircle, Calculator,
  Settings2, Layers, Clock, FileText, Sparkles, ArrowRight, ArrowLeft,
  GitFork, Eye, Check, ChevronDown, ChevronUp, ShieldCheck,
  Sliders, Info, RotateCcw, CheckSquare, Square, Filter, BookOpen
} from 'lucide-react';
import { BLOOM_LEVELS, PAPER_BLOOM_LEVELS, BLOOM_VERBS, bloomLabel, bloomCode, maxBloomLevelForCO } from '../../utils/bloom';
import { ExaminationPatternMatrix, DEFAULT_ASSESSMENT_COLUMNS, DEFAULT_ASSESSMENT_MODULE_MAPPING, getCumulativeBloomLabel, END_TERM_TOTAL, isEndTerm } from './ExaminationPatternMatrix';
import { apiClient } from '../../api/client';

interface Step4Props {
  examName: string;
  setExamName: (val: string) => void;
  examType: string;
  setExamType: (val: string) => void;
  targetTotalMarks: number;
  setTargetTotalMarks: (val: number) => void;
  durationMinutes: number;
  setDurationMinutes: (val: number) => void;
  numSets: number;
  setNumSets: (val: number) => void;
  instructions: string;
  setInstructions: (val: string) => void;
  similarityThreshold: number;
  setSimilarityThreshold: (val: number) => void;

  categories: MarksCategoryConfig[];
  setCategories: React.Dispatch<React.SetStateAction<MarksCategoryConfig[]>>;
  modules: ModuleItem[];
  availableCOs?: { code: string; description: string }[];
  subjectId?: number | null;
  selectedAssessment?: string;
  setSelectedAssessment?: (val: string) => void;
  examinationPattern?: any;
  setExaminationPattern?: (val: any) => void;
  onCOsChange?: (cos: { code: string; description: string }[]) => void;

  onGenerate: () => void;
  onBack: () => void;
}

export const Step4ExamConfiguration: React.FC<Step4Props> = ({
  examName,
  setExamName,
  examType,
  setExamType,
  targetTotalMarks,
  setTargetTotalMarks,
  durationMinutes,
  setDurationMinutes,
  numSets,
  setNumSets,
  instructions,
  setInstructions,
  similarityThreshold,
  setSimilarityThreshold,
  categories,
  setCategories,
  modules,
  availableCOs = [],
  subjectId,
  selectedAssessment = 'End Term',
  setSelectedAssessment,
  examinationPattern,
  setExaminationPattern,
  onCOsChange,
  onGenerate,
  onBack,
}) => {
  const includedModules = modules.filter((m) => m.is_included);
  const [internalAssessment, setInternalAssessment] = useState(selectedAssessment);
  const activeAssessment = selectedAssessment || internalAssessment;

  // Configurable Examination-to-Module Mapping
  const [examModuleMapping, setExamModuleMapping] = useState<Record<string, number[] | 'all'>>(() => {
    return (examinationPattern as any)?.assessment_module_mapping || DEFAULT_ASSESSMENT_MODULE_MAPPING;
  });
  const [showMappingConfig, setShowMappingConfig] = useState(false);
  const [mappingSaveSuccess, setMappingSaveSuccess] = useState(false);

  useEffect(() => {
    if ((examinationPattern as any)?.assessment_module_mapping) {
      setExamModuleMapping((examinationPattern as any).assessment_module_mapping);
    }
  }, [examinationPattern]);

  const getPermittedModuleNumbers = (
    assessment: string,
    mapping: Record<string, number[] | 'all'>,
    allModules: ModuleItem[]
  ): number[] => {
    const allNums = allModules.map((m) => m.module_number);
    if (!assessment) return allNums;

    let matchedKey = Object.keys(mapping).find(
      (k) =>
        k.toLowerCase() === assessment.toLowerCase() ||
        k.toLowerCase().includes(assessment.toLowerCase()) ||
        assessment.toLowerCase().includes(k.toLowerCase())
    );

    if (!matchedKey) {
      const low = assessment.toLowerCase();
      if (low.includes('ca1')) matchedKey = 'CA1';
      else if (low.includes('mid')) matchedKey = 'Mid Term';
      else if (low.includes('ca2')) matchedKey = 'CA2';
      else if (low.includes('ca3')) matchedKey = 'CA3';
      else if (low.includes('end')) matchedKey = 'End Term';
    }

    const rule = matchedKey ? mapping[matchedKey] : 'all';
    if (rule === 'all' || !rule) return allNums;
    if (Array.isArray(rule)) {
      const filtered = rule.filter((n) => typeof n === 'number' && !isNaN(n));
      return filtered.length > 0 ? filtered : allNums;
    }
    return allNums;
  };

  // Modules follow the COs that carry marks for the active assessment in the pattern table:
  // CA1 with marks on CO1 and CO2 shows the modules of CO1 and CO2. A module belongs to a CO through
  // its CO mapping from the course plan, or else by number (Module k <-> COk).
  const coDrivenModuleNumbers = useMemo((): number[] | null => {
    const pat: any = examinationPattern;
    const col = (pat?.assessment_columns || []).find((c: string) => c.toLowerCase() === (activeAssessment || '').toLowerCase());
    if (!col) return null;
    const norm = (x: string) => String(x || '').toUpperCase().replace(/\s/g, '');
    const activeCOs: string[] = (pat?.rows || [])
      .filter((r: any) => Number(r.marks?.[col]) > 0)
      .map((r: any) => norm(r.co_code));
    if (!activeCOs.length) return null;
    const modCOs = (m: ModuleItem): string[] => {
      const raw: any = (m as any).co_mapping;
      const list = Array.isArray(raw) ? raw : String(raw || '').split(/[,;/]/);
      return list.map(norm).filter(Boolean);
    };
    const nums = new Set<number>();
    activeCOs.forEach((co) => {
      const mapped = includedModules.filter((m) => modCOs(m).includes(co));
      if (mapped.length) mapped.forEach((m) => nums.add(m.module_number));
      else {
        const k = parseInt(co.replace(/\D/g, ''), 10);
        if (includedModules.some((m) => m.module_number === k)) nums.add(k);
      }
    });
    return nums.size ? Array.from(nums).sort((a, b) => a - b) : null;
  }, [examinationPattern, activeAssessment, includedModules]);

  const permittedModuleNumbers = useMemo(() => {
    // The end-semester examination covers the whole syllabus: every included module, whatever the CO marks.
    if (isEndTerm(activeAssessment)) return includedModules.map((m) => m.module_number);
    return coDrivenModuleNumbers || getPermittedModuleNumbers(activeAssessment, examModuleMapping, includedModules);
  }, [coDrivenModuleNumbers, activeAssessment, examModuleMapping, includedModules]);

  const activeModulesForExam = useMemo(() => {
    const filtered = includedModules.filter((m) =>
      permittedModuleNumbers.includes(m.module_number)
    );
    return filtered.length > 0 ? filtered : includedModules;
  }, [includedModules, permittedModuleNumbers]);

  const handleSaveModuleMapping = async (newMapping: Record<string, number[] | 'all'>) => {
    setExamModuleMapping(newMapping);
    const updatedPattern = {
      ...(examinationPattern || {
        assessment_columns: DEFAULT_ASSESSMENT_COLUMNS,
        rows: [],
      }),
      assessment_module_mapping: newMapping,
    };
    if (setExaminationPattern) {
      setExaminationPattern(updatedPattern);
    }
    if (subjectId) {
      try {
        await apiClient.saveExaminationPattern(subjectId, updatedPattern);
        setMappingSaveSuccess(true);
        setTimeout(() => setMappingSaveSuccess(false), 3000);
      } catch (e) {
        console.error('Failed to save module mapping', e);
      }
    }
  };

  const handleResetModuleMapping = () => {
    handleSaveModuleMapping(DEFAULT_ASSESSMENT_MODULE_MAPPING);
  };

  const updateAssessment = (val: string) => {
    if (setSelectedAssessment) setSelectedAssessment(val);
    else setInternalAssessment(val);
  };

  const handleSelectAssessment = (assessment: string, colTotal: number, coMarks: Record<string, number>) => {
    updateAssessment(assessment);
    setExamType(assessment);
    setExamName(assessment === 'End Term' ? 'End Semester Final Examination 2026' : `${assessment} Examination`);
    if (isEndTerm(assessment)) colTotal = END_TERM_TOTAL;   // end-semester papers are always out of 100
    setTargetTotalMarks(colTotal);

    // Adapt category questions to match selected assessment total marks and active COs
    const activeCOsList = Object.keys(coMarks);
    const primaryCO = activeCOsList[0] || (availableCOs[0]?.code || 'CO1');
    const primaryBloom = primaryCO === 'CO1' ? 'Remember' : primaryCO === 'CO2' ? 'Understand' : 'Apply';

    if (colTotal === 15) {
      setCategories([
        {
          category_id: 'cat_part_a',
          name: `Part A (Short Answer - 5Q x 1M = 5M) [${primaryCO}]`,
          question_type: 'short answer',
          marks_per_question: 1,
          num_questions: 5,
          module_distribution: {},
          difficulty: 'Easy',
          bloom_level: 'Remember',
          co_level: primaryCO,
          has_internal_choice: false,
          enable_internal_choice: false,
          num_main_questions: 5,
          alternatives_per_question: 2,
          num_answerable_questions: 5,
        },
        {
          category_id: 'cat_part_b',
          name: `Part B (Descriptive - 2Q x 5M = 10M) [${primaryCO}]`,
          question_type: 'descriptive',
          marks_per_question: 5,
          num_questions: 2,
          module_distribution: {},
          difficulty: 'Medium',
          bloom_level: primaryBloom,
          co_level: primaryCO,
          has_internal_choice: false,
          enable_internal_choice: false,
          num_main_questions: 2,
          alternatives_per_question: 2,
          num_answerable_questions: 2,
        },
      ]);
    } else if (colTotal === 20) {
      setCategories([
        {
          category_id: 'cat_part_a',
          name: `Part A (Short Answer - 5Q x 2M = 10M) [${primaryCO}]`,
          question_type: 'short answer',
          marks_per_question: 2,
          num_questions: 5,
          module_distribution: {},
          difficulty: 'Easy',
          bloom_level: 'Remember',
          co_level: primaryCO,
          has_internal_choice: false,
          enable_internal_choice: false,
          num_main_questions: 5,
          alternatives_per_question: 2,
          num_answerable_questions: 5,
        },
        {
          category_id: 'cat_part_b',
          name: `Part B (Analytical - 2Q x 5M = 10M) [${primaryCO}]`,
          question_type: 'descriptive',
          marks_per_question: 5,
          num_questions: 2,
          module_distribution: {},
          difficulty: 'Medium',
          bloom_level: primaryBloom,
          co_level: primaryCO,
          has_internal_choice: false,
          enable_internal_choice: false,
          num_main_questions: 2,
          alternatives_per_question: 2,
          num_answerable_questions: 2,
        },
      ]);
    } else if (colTotal === 50) {
      const co1 = activeCOsList[0] || 'CO1';
      const co2 = activeCOsList[1] || 'CO2';
      setCategories([
        {
          category_id: 'cat_part_a',
          name: `Part A (5Q x 2M = 10M) [${co1}]`,
          question_type: 'short answer',
          marks_per_question: 2,
          num_questions: 5,
          module_distribution: {},
          difficulty: 'Easy',
          bloom_level: 'Remember',
          co_level: co1,
          has_internal_choice: false,
          enable_internal_choice: false,
          num_main_questions: 5,
          alternatives_per_question: 2,
          num_answerable_questions: 5,
        },
        {
          category_id: 'cat_part_b',
          name: `Part B (4Q x 5M = 20M) [${co1} & ${co2}]`,
          question_type: 'descriptive',
          marks_per_question: 5,
          num_questions: 4,
          module_distribution: {},
          difficulty: 'Medium',
          bloom_level: 'Understand',
          co_level: co1,
          has_internal_choice: false,
          enable_internal_choice: false,
          num_main_questions: 4,
          alternatives_per_question: 2,
          num_answerable_questions: 4,
        },
        {
          category_id: 'cat_part_c',
          name: `Part C (2Q x 10M = 20M) [${co2}]`,
          question_type: 'descriptive',
          marks_per_question: 10,
          num_questions: 2,
          module_distribution: {},
          difficulty: 'Hard',
          bloom_level: maxBloomLevelForCO(co2).name,
          co_level: co2,
          has_internal_choice: false,
          enable_internal_choice: false,
          num_main_questions: 2,
          alternatives_per_question: 2,
          num_answerable_questions: 2,
        },
      ]);
    } else if (colTotal === 100 || colTotal === 105) {
      const topCO = activeCOsList[activeCOsList.length - 1] || 'CO5';
      // End Term: Part A 10 x 2M; Part B 4 Either/Or pairs (Q11 (a)+(b) OR Q12 (a)+(b), ...) = 16 printed, 8 x 10M answered.
      // The module matrix is filled at once (4 modules: 3,3,2,2 / 4,4,4,4; 5 modules: 2,2,2,2,2 / 0,4,4,4,4).
      const partA: MarksCategoryConfig = {
        category_id: 'cat_2m',
        name: 'Part A (Short Answer - 10Q x 2M = 20M)',
        question_type: 'short answer',
        marks_per_question: 2,
        num_questions: 10,
        module_distribution: {},
        difficulty: 'Easy',
        bloom_level: 'Remember',
        co_level: activeCOsList[0] || 'CO1',
        has_internal_choice: false,
        enable_internal_choice: false,
        num_main_questions: 10,
        alternatives_per_question: 2,
        num_answerable_questions: 10,
      };
      const partB: MarksCategoryConfig = {
        category_id: 'cat_10m',
        name: `Part B (Comprehensive Evaluation - 8Q x 10M = 80M) [${topCO}]`,
        question_type: 'descriptive',
        marks_per_question: 10,
        num_questions: 16,
        module_distribution: {},
        difficulty: 'Hard',
        bloom_level: maxBloomLevelForCO(topCO).name,
        co_level: topCO,
        has_internal_choice: true,
        enable_internal_choice: true,
        choice_style: 'question_pair',
        num_main_questions: 4,
        alternatives_per_question: 2,
        num_answerable_questions: 4,
      };
      setCategories([partA, partB].map((c) => ({ ...c, module_distribution: defaultDistribution(c, getCategoryPrintedQuestions(c)) })));
    }
  };
  const [showFormatPreview, setShowFormatPreview] = useState(true);

  // Helper calculations to strictly distinguish between printed questions and answerable questions
  // Internal choice (default format): EITHER Q(n) with parts (a)+(b) OR Q(n+1) with parts (a)+(b).
  // "Main question pairs" = number of such Either/Or groups; each part carries "marks per question".
  const isPairStyle = (cat: MarksCategoryConfig) =>
    (cat.has_internal_choice || cat.enable_internal_choice || false) && (cat as any).choice_style !== 'alternatives';
  const pairsOf = (cat: MarksCategoryConfig) =>
    cat.num_main_questions && cat.num_main_questions > 0 ? cat.num_main_questions : Math.max(1, Math.floor((cat.num_questions || 4) / 4));

  const getCategoryAnswerableMarks = (cat: MarksCategoryConfig): number => {
    const isChoice = cat.has_internal_choice || cat.enable_internal_choice || false;
    if (isPairStyle(cat)) return pairsOf(cat) * 2 * (Number(cat.marks_per_question) || 0);
    if (isChoice) {
      const numMain = cat.num_main_questions !== undefined && cat.num_main_questions > 0
        ? cat.num_main_questions
        : (cat.num_questions > 0 ? Math.floor(cat.num_questions / 2) : 0);
      const numAns = cat.num_answerable_questions !== undefined && cat.num_answerable_questions > 0
        ? cat.num_answerable_questions
        : numMain;
      return numAns * (Number(cat.marks_per_question) || 0);
    }
    return (Number(cat.num_questions) || 0) * (Number(cat.marks_per_question) || 0);
  };

  const getCategoryPrintedQuestions = (cat: MarksCategoryConfig): number => {
    const isChoice = cat.has_internal_choice || cat.enable_internal_choice || false;
    if (isPairStyle(cat)) return pairsOf(cat) * 4;   // 11(a), 11(b), 12(a), 12(b) per pair
    if (isChoice) {
      const numMain = cat.num_main_questions !== undefined && cat.num_main_questions > 0
        ? cat.num_main_questions
        : (cat.num_questions > 0 ? Math.floor(cat.num_questions / 2) : 0);
      return numMain * 2; // Always exactly 2 alternatives: (a) and (b)
    }
    return Number(cat.num_questions) || 0;
  };

  const getCategoryAnswerableQuestions = (cat: MarksCategoryConfig): number => {
    const isChoice = cat.has_internal_choice || cat.enable_internal_choice || false;
    if (isPairStyle(cat)) return pairsOf(cat) * 2;   // both parts of one question per pair
    if (isChoice) {
      const numMain = cat.num_main_questions !== undefined && cat.num_main_questions > 0
        ? cat.num_main_questions
        : (cat.num_questions > 0 ? Math.floor(cat.num_questions / 2) : 0);
      return cat.num_answerable_questions !== undefined && cat.num_answerable_questions > 0
        ? cat.num_answerable_questions
        : numMain;
    }
    return Number(cat.num_questions) || 0;
  };

  /**
   * Default module-wise distribution of one part (category), used everywhere the matrix is (re)filled, for any course:
   *  - Either/Or pairs (Q11 (a)+(b) OR Q12 (a)+(b)): all four printed parts of a pair are on one module and CO, so
   *    modules receive whole pairs (4 printed questions). Pairs are spread evenly; when there are more modules than
   *    pairs, the later modules get them and the introductory Module 1 gets none.
   *    4 modules, 4 pairs -> 4,4,4,4      5 modules, 4 pairs -> 0,4,4,4,4
   *  - Other parts: questions spread evenly, leftovers to the first modules.
   *    10 questions, 4 modules -> 3,3,2,2   10 questions, 5 modules -> 2,2,2,2,2
   * Modules outside this examination are kept at 0.
   */
  const defaultDistribution = (cat: MarksCategoryConfig, printed: number): Record<string, number> => {
    const dist: Record<string, number> = {};
    includedModules.forEach((m) => { dist[String(m.id || m.module_number)] = 0; });
    const mods = activeModulesForExam;
    const n = mods.length;
    if (n === 0) return dist;
    if (isPairStyle(cat) && printed > 0 && printed % 4 === 0) {
      const pairs = printed / 4;
      const base = Math.floor(pairs / n);
      const extra = pairs % n;
      mods.forEach((m, i) => { dist[String(m.id || m.module_number)] = 4 * (base + (i >= n - extra ? 1 : 0)); });
    } else {
      const base = Math.floor(printed / n);
      let rem = printed % n;
      mods.forEach((m) => {
        dist[String(m.id || m.module_number)] = base + (rem > 0 ? 1 : 0);
        if (rem > 0) rem--;
      });
    }
    return dist;
  };

  // Synchronize module distribution keys whenever active modules or exam type change
  useEffect(() => {
    if (activeModulesForExam.length === 0) return;
    setCategories((prev) =>
      prev.map((cat) => ({ ...cat, module_distribution: defaultDistribution(cat, getCategoryPrintedQuestions(cat)) }))
    );
  }, [activeAssessment, permittedModuleNumbers.join(','), activeModulesForExam.length]);

  const handleAddCategory = () => {
    const newId = `cat_${Date.now()}`;
    const defaultModDist: Record<string, number> = {};
    includedModules.forEach((m) => {
      defaultModDist[String(m.id || m.module_number)] = 0;
    });
    activeModulesForExam.forEach((m) => {
      defaultModDist[String(m.id || m.module_number)] = 1;
    });

    setCategories((prev) => [
      ...prev,
      {
        category_id: newId,
        name: 'Descriptive Questions',
        question_type: 'descriptive',
        marks_per_question: 10,
        num_questions: activeModulesForExam.length,
        module_distribution: defaultModDist,
        difficulty: 'Medium',
        bloom_level: 'Apply',
        co_level: availableCOs.length > 0 ? availableCOs[0].code : '',
        has_internal_choice: false,
        enable_internal_choice: false,
        num_main_questions: activeModulesForExam.length,
        alternatives_per_question: 2,
        num_answerable_questions: activeModulesForExam.length,
      },
    ]);
  };

  const handleRemoveCategory = (id: string) => {
    setCategories((prev) => prev.filter((c) => c.category_id !== id));
  };

  const handleCategoryFieldChange = (
    id: string,
    field: keyof MarksCategoryConfig,
    value: any
  ) => {
    setCategories((prev) =>
      prev.map((cat) => {
        if (cat.category_id !== id) return cat;

        const updated = { ...cat };

        if (field === 'num_questions') {
          const newTotal = Math.max(0, parseInt(value, 10) || 0);
          updated.num_questions = newTotal;
          if (updated.has_internal_choice) {
            updated.alternatives_per_question = 2;
            updated.num_main_questions = Math.max(1, Math.floor(newTotal / 4));
            updated.num_answerable_questions = updated.num_main_questions;
          }
          if (activeModulesForExam.length > 0) {
            updated.module_distribution = defaultDistribution(updated, getCategoryPrintedQuestions(updated));
          }
        } else if (field === 'marks_per_question') {
          updated.marks_per_question = Math.max(1, parseInt(value, 10) || 1);
        } else {
          (updated as any)[field] = value;
        }

        return updated;
      })
    );
  };

  const handleToggleInternalChoice = (catId: string, enabled: boolean) => {
    setCategories((prev) =>
      prev.map((cat) => {
        if (cat.category_id !== catId) return cat;
        if (enabled) {
          // number of Either/Or groups: Q(n) [(a)+(b)] OR Q(n+1) [(a)+(b)]
          const currentMain = cat.num_main_questions || Math.max(1, Math.floor((cat.num_questions || 2) / 2));
          const safeMain = Math.max(1, currentMain);
          const safePrinted = safeMain * 4; // 4 printed parts per group

          const next = {
            ...cat,
            has_internal_choice: true,
            enable_internal_choice: true,
            choice_style: 'question_pair' as const,
            num_main_questions: safeMain,
            alternatives_per_question: 2,
            num_answerable_questions: safeMain,
            num_questions: safePrinted,
          };
          return { ...next, module_distribution: defaultDistribution(next, safePrinted) };
        } else {
          const normalQuestions = (cat.num_main_questions || Math.max(1, Math.floor(cat.num_questions / 4))) * 2;
          const next = {
            ...cat,
            has_internal_choice: false,
            enable_internal_choice: false,
            alternatives_per_question: 2,
            num_questions: normalQuestions,
          };
          return { ...next, module_distribution: defaultDistribution(next, normalQuestions) };
        }
      })
    );
  };

  const handleChoiceFieldChange = (
    catId: string,
    field: 'num_main_questions' | 'alternatives_per_question' | 'num_answerable_questions',
    value: number
  ) => {
    setCategories((prev) =>
      prev.map((cat) => {
        if (cat.category_id !== catId) return cat;
        const updated = { ...cat };
        const safeVal = Math.max(1, value);

        if (field === 'num_main_questions') {
          updated.num_main_questions = safeVal;
          updated.alternatives_per_question = 2;
          updated.num_questions = safeVal * 4; // Q(n) (a)+(b) OR Q(n+1) (a)+(b)
          if (updated.num_answerable_questions === undefined || updated.num_answerable_questions === cat.num_main_questions) {
            updated.num_answerable_questions = safeVal;
          }
        } else if (field === 'num_answerable_questions') {
          updated.num_answerable_questions = Math.min(safeVal, updated.num_main_questions || safeVal);
        } else {
          updated.alternatives_per_question = 2;
        }

        // Rebalance module distribution across active modules
        if (activeModulesForExam.length > 0) {
          updated.module_distribution = defaultDistribution(updated, getCategoryPrintedQuestions(updated));
        }

        return updated;
      })
    );
  };

  const getModKey = (m: ModuleItem) => String(m.module_number);
  const getModCount = (cat: MarksCategoryConfig, m: ModuleItem) => {
    const kNum = String(m.module_number);
    if (cat.module_distribution?.[kNum] !== undefined) {
      return Number(cat.module_distribution[kNum]) || 0;
    }
    if (m.id && cat.module_distribution?.[String(m.id)] !== undefined) {
      return Number(cat.module_distribution[String(m.id)]) || 0;
    }
    return 0;
  };

  const handleModuleCountChange = (catId: string, modNumber: number | string, count: number, oldId?: number) => {
    setCategories((prev) =>
      prev.map((cat) => {
        if (cat.category_id !== catId) return cat;
        const safeCount = Math.max(0, parseInt(String(count), 10) || 0);
        const kNum = String(modNumber);
        const newDist = { ...cat.module_distribution, [kNum]: safeCount };
        if (oldId && String(oldId) !== kNum) {
          delete newDist[String(oldId)];
        }
        const newTotalQuestions = Object.values(newDist).reduce((sum, c) => sum + (Number(c) || 0), 0);
        
        const updated = {
          ...cat,
          module_distribution: newDist,
          num_questions: newTotalQuestions,
        };
        if (updated.has_internal_choice) {
          updated.alternatives_per_question = 2;
          updated.num_main_questions = Math.max(1, Math.floor(newTotalQuestions / 4));
          updated.num_answerable_questions = updated.num_main_questions;
        }
        return updated;
      })
    );
  };

  // Per-category question counts per Bloom level (optional). Counts are per printed question, or per
  // question pair (Either/Or) when the category has internal choice. All zero = follow each CO's level.
  const bloomSlotsFor = (cat: MarksCategoryConfig) =>
    isPairStyle(cat)
      ? pairsOf(cat) * 2
      : cat.has_internal_choice || cat.enable_internal_choice
      ? (cat.num_main_questions || Math.max(1, Math.floor((cat.num_questions || 0) / 2)))
      : getCategoryPrintedQuestions(cat);
  const bloomSum = (cat: MarksCategoryConfig) =>
    Object.values(cat.bloom_distribution || {}).reduce((a, b) => a + (Number(b) || 0), 0);
  const handleBloomCountChange = (catId: string, code: string, value: string) => {
    setCategories((prev) =>
      prev.map((cat) =>
        cat.category_id !== catId
          ? cat
          : { ...cat, bloom_distribution: { ...(cat.bloom_distribution || {}), [code]: Math.max(0, parseInt(value, 10) || 0) } }
      )
    );
  };
  const clearBloomCounts = (catId: string) =>
    setCategories((prev) => prev.map((cat) => (cat.category_id !== catId ? cat : { ...cat, bloom_distribution: {} })));
  const bloomCountsValid = categories.every((cat) => bloomSum(cat) === 0 || bloomSum(cat) === bloomSlotsFor(cat));

  // Optional sub-questions ((a)/(b) inside a question) for every part except Part A. Nothing is split
  // unless the faculty adds parts to a question. Keys: "3" = 3rd question of the category; "2a" / "2b" =
  // alternative (a) / (b) of the 2nd Either/Or pair.
  const isPartA = (cat: MarksCategoryConfig, idx: number) =>
    /\b(part|section)\s*a\b/i.test(cat.name || '') || (idx === 0 && !/\b(part|section)\s*[b-z]\b/i.test(cat.name || '') && cat.marks_per_question <= 2);
  const slotKeysFor = (cat: MarksCategoryConfig): string[] => {
    const isChoice = cat.has_internal_choice || cat.enable_internal_choice;
    // EITHER Q(n) OR Q(n+1): one entry per pair sets the marks and Bloom level of parts (a) and (b); Q(n+1) mirrors Q(n)
    if (isPairStyle(cat)) return Array.from({ length: pairsOf(cat) }, (_, i) => `pair${i + 1}`);
    if (isChoice) {
      const pairs = cat.num_main_questions || Math.max(1, Math.floor((cat.num_questions || 0) / 2));
      return Array.from({ length: pairs }, (_, i) => [`${i + 1}a`, `${i + 1}b`]).flat();
    }
    return Array.from({ length: Number(cat.num_questions) || 0 }, (_, i) => String(i + 1));
  };
  const setSubParts = (catId: string, key: string, parts: SubPartSpec[] | null) =>
    setCategories((prev) => prev.map((cat) => {
      if (cat.category_id !== catId) return cat;
      const next = { ...(cat.sub_parts || {}) };
      if (parts && parts.length) next[key] = parts; else delete next[key];
      return { ...cat, sub_parts: next };
    }));
  const subPartsOk = (cat: MarksCategoryConfig) => {
    const keys = new Set(slotKeysFor(cat));
    const total = isPairStyle(cat) ? 2 * cat.marks_per_question : cat.marks_per_question;
    return Object.entries(cat.sub_parts || {}).every(([k, parts]) =>
      !keys.has(k) || (parts.length >= 2 && (!isPairStyle(cat) || parts.length === 2) && parts.every((p) => p.marks > 0)
        && parts.reduce((a, p) => a + (Number(p.marks) || 0), 0) === total
        // an (i)/(ii) split inside a part must add up to that part's marks
        && parts.every((p) => !p.split || (p.split.length === 2 && p.split.every((s) => s.marks > 0)
          && p.split.reduce((a, s) => a + (Number(s.marks) || 0), 0) === Number(p.marks)))));
  };
  const subPartsValid = categories.every(subPartsOk);
  // printed number of the first question of each category (Part B continues after Part A, ...)
  const firstNumberOf = (idx: number) => 1 + categories.slice(0, idx).reduce((acc, c) =>
    acc + (isPairStyle(c) ? pairsOf(c) * 2
      : (c.has_internal_choice || c.enable_internal_choice)
      ? (c.num_main_questions || Math.max(1, Math.floor((c.num_questions || 0) / 2)))
      : (Number(c.num_questions) || 0)), 0);

  // Live Aggregate Calculations
  const totalPrintedQuestions = categories.reduce((sum, cat) => sum + getCategoryPrintedQuestions(cat), 0);
  const totalAnswerableQuestions = categories.reduce((sum, cat) => sum + getCategoryAnswerableQuestions(cat), 0);
  const calculatedTotalMarks = categories.reduce((sum, cat) => sum + getCategoryAnswerableMarks(cat), 0);

  const endTermActive = isEndTerm(activeAssessment) || isEndTerm(examType);
  useEffect(() => {
    if (endTermActive && targetTotalMarks !== END_TERM_TOTAL) setTargetTotalMarks(END_TERM_TOTAL);
  }, [endTermActive, targetTotalMarks]);

  const marksDiscrepancy = calculatedTotalMarks - targetTotalMarks;
  const isMarksValid = calculatedTotalMarks === targetTotalMarks && calculatedTotalMarks > 0;

  // Validate module sums match total printed questions across active modules
  const moduleAllocationsMatch = categories.every((cat) => {
    const targetQ = getCategoryPrintedQuestions(cat);
    if (targetQ === 0) return true;
    const sumMod = activeModulesForExam.reduce(
      (s, m) => s + getModCount(cat, m),
      0
    );
    return sumMod === targetQ;
  });

  const noDisallowedModuleAllocations = categories.every((cat) => {
    return Object.entries(cat.module_distribution || {}).every(([k, count]) => {
      if (!count || Number(count) <= 0) return true;
      return activeModulesForExam.some((m) => String(m.module_number) === k || String(m.id) === k);
    });
  });

  const isValidToGenerate = isMarksValid && moduleAllocationsMatch && noDisallowedModuleAllocations && bloomCountsValid && subPartsValid && activeModulesForExam.length > 0;

  return (
    <div className="space-y-6">
      {/* 0. CONTINUOUS ASSESSMENT & CO EXAMINATION PATTERN MATRIX */}
      <ExaminationPatternMatrix
        subjectId={subjectId}
        moduleCount={modules.length}
        selectedAssessment={activeAssessment}
        onSelectAssessment={handleSelectAssessment}
        availableCOs={availableCOs}
        onPatternChange={setExaminationPattern}
        onCOsChange={onCOsChange}
      />

      {/* 1. EXAMINATION DETAILS & SETTINGS */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
        <h3 className="text-sm font-bold text-slate-800 border-b border-slate-100 pb-2 flex items-center gap-2">
          <Settings2 className="w-4 h-4 text-indigo-600" />
          1. Examination Parameters & Pattern
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Examination Title <span className="text-rose-500">*</span>
            </label>
            <input
              type="text"
              required
              value={examName}
              onChange={(e) => setExamName(e.target.value)}
              placeholder="e.g. End Semester Final Examination"
              className="w-full px-3.5 py-2.5 rounded-xl text-xs border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Examination Type <span className="text-rose-500">*</span>
            </label>
            <select
              value={examType}
              onChange={(e) => {
                setExamType(e.target.value);
                updateAssessment(e.target.value);
              }}
              className="w-full px-3.5 py-2.5 rounded-xl text-xs border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-semibold"
            >
              <option value="End Term">End Term (End-Semester Examination)</option>
              <option value="Mid Term">Mid Term (Mid-Semester Examination)</option>
              <option value="CA1">CA1 (Continuous Assessment 1)</option>
              <option value="CA2">CA2 (Continuous Assessment 2)</option>
              <option value="CA3">CA3 (Continuous Assessment 3)</option>
              <option value="End-Semester Examination">End-Semester Examination</option>
              <option value="Mid-Semester Examination">Mid-Semester Examination</option>
              <option value="Internal Assessment">Internal Assessment (Test 1 / Test 2)</option>
              <option value="Model Examination">Model Examination</option>
              <option value="Custom Examination">Custom Institutional Examination</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Number of Sets (Set A, B, C...) <span className="text-rose-500">*</span>
            </label>
            <div className="flex gap-2">
              {[1, 2, 3, 4].map((num) => (
                <button
                  key={num}
                  type="button"
                  onClick={() => setNumSets(num)}
                  className={`flex-1 py-2 text-xs font-bold rounded-xl border transition ${
                    numSets === num
                      ? 'bg-indigo-600 text-white border-indigo-600 shadow-2xs'
                      : 'bg-slate-50 border-slate-200 text-slate-700 hover:bg-slate-100'
                  }`}
                >
                  {num}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Target Total Marks per Set <span className="text-rose-500">*</span>
            </label>
            <div className="flex gap-2">
              {[25, 50, 100].map((mVal) => (
                <button
                  key={mVal}
                  type="button"
                  disabled={endTermActive && mVal !== END_TERM_TOTAL}
                  onClick={() => setTargetTotalMarks(mVal)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold border transition ${
                    targetTotalMarks === mVal
                      ? 'bg-indigo-600 text-white border-indigo-600'
                      : 'bg-slate-50 border-slate-200 text-slate-700'
                  }`}
                >
                  {mVal}M
                </button>
              ))}
              <input
                type="number"
                min={1}
                value={targetTotalMarks}
                disabled={endTermActive}
                onChange={(e) => setTargetTotalMarks(Math.max(1, parseInt(e.target.value) || 0))}
                className="w-20 px-2 py-1.5 font-bold text-xs text-center border border-slate-200 bg-slate-50 rounded-xl disabled:opacity-60"
              />
            </div>
            {endTermActive && (
              <p className="text-[10px] text-slate-500 mt-1">End Term papers are always out of {END_TERM_TOTAL} marks.</p>
            )}
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Duration (Minutes)
            </label>
            <input
              type="number"
              min={15}
              step={15}
              value={durationMinutes}
              onChange={(e) => setDurationMinutes(Math.max(15, parseInt(e.target.value) || 0))}
              className="w-full px-3.5 py-2.5 rounded-xl text-xs border border-slate-200 bg-slate-50"
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Uniqueness Cosine Threshold
            </label>
            <div className="flex items-center gap-2 pt-1.5">
              <input
                type="range"
                min={0.5}
                max={0.95}
                step={0.05}
                value={similarityThreshold}
                onChange={(e) => setSimilarityThreshold(parseFloat(e.target.value))}
                className="flex-1 accent-indigo-600"
              />
              <span className="font-mono text-xs font-bold text-indigo-700 w-10 text-right">
                {similarityThreshold.toFixed(2)}
              </span>
            </div>
          </div>
        </div>

        <div>
          <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
            General Instructions to Candidates
          </label>
          <textarea
            rows={2}
            value={instructions}
            onChange={(e) => setInstructions(e.target.value)}
            className="w-full px-3.5 py-2 rounded-xl text-xs border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
      </div>

      {/* 2. DYNAMIC MARKS CATEGORIES */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-sm font-bold text-slate-800">2. Question Types & Marks Categories</h3>
            <p className="text-xs text-slate-500 mt-0.5">Define any custom marks categories (e.g. 2, 5, 10, 15, or custom marks).</p>
          </div>
          <button
            type="button"
            onClick={handleAddCategory}
            className="px-3.5 py-1.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 rounded-xl text-xs font-bold flex items-center gap-1.5 transition"
          >
            <Plus className="w-3.5 h-3.5" /> Add Marks Category
          </button>
        </div>

        <div className="space-y-3">
          {categories.map((cat) => (
            <div key={cat.category_id} className="p-4 bg-slate-50 border border-slate-200 rounded-2xl space-y-3">
              <div className="flex flex-wrap sm:flex-nowrap items-center gap-3">
                <div className="w-full sm:w-1/3">
                  <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Category Label</label>
                  <input
                    type="text"
                    value={cat.name}
                    onChange={(e) => handleCategoryFieldChange(cat.category_id, 'name', e.target.value)}
                    className="w-full px-3 py-1.5 bg-white border border-slate-200 rounded-xl text-xs font-bold"
                  />
                </div>

                <div className="w-1/2 sm:w-28">
                  <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Marks Each</label>
                  <input
                    type="number"
                    min={1}
                    value={cat.marks_per_question}
                    onChange={(e) =>
                      handleCategoryFieldChange(cat.category_id, 'marks_per_question', Math.max(1, parseInt(e.target.value) || 1))
                    }
                    className="w-full px-3 py-1.5 bg-white border border-slate-200 rounded-xl text-xs font-bold text-center"
                  />
                </div>

                <div className="w-1/2 sm:w-32">
                  <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Printed Qs</label>
                  <input
                    type="number"
                    min={0}
                    value={getCategoryPrintedQuestions(cat)}
                    onChange={(e) => handleCategoryFieldChange(cat.category_id, 'num_questions', e.target.value)}
                    disabled={cat.has_internal_choice}
                    className={`w-full px-3 py-1.5 rounded-xl text-xs font-bold text-center border ${
                      cat.has_internal_choice
                        ? 'bg-slate-100 border-slate-300 text-slate-500 cursor-not-allowed'
                        : 'bg-white border-indigo-300 text-indigo-700'
                    }`}
                    title={cat.has_internal_choice ? 'Configured in Internal Choice Section below' : 'Total printed questions'}
                  />
                </div>

                <div className="w-full sm:w-36">
                  <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Question Type</label>
                  <select
                    value={cat.question_type}
                    onChange={(e) => handleCategoryFieldChange(cat.category_id, 'question_type', e.target.value)}
                    className="w-full px-2 py-1.5 bg-white border border-slate-200 rounded-xl text-xs text-slate-700"
                  >
                    <option value="short answer">Short Answer</option>
                    <option value="descriptive">Descriptive</option>
                    <option value="numerical">Numerical</option>
                    <option value="application-based">Application</option>
                    <option value="case-based">Case-Based</option>
                  </select>
                </div>

                <div className="w-1/2 sm:w-32">
                  <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Bloom's Level</label>
                  <select
                    value={cat.bloom_level || 'Understand'}
                    onChange={(e) => handleCategoryFieldChange(cat.category_id, 'bloom_level', e.target.value)}
                    className="w-full px-2 py-1.5 bg-white border border-slate-200 rounded-xl text-xs text-slate-700"
                  >
                    {PAPER_BLOOM_LEVELS.map((b) => (
                      <option key={b.code} value={b.value}>{b.code} {b.name}</option>
                    ))}
                  
                  </select>
                </div>

                {availableCOs.length > 0 && (
                  <div className="w-1/2 sm:w-28">
                    <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Target CO</label>
                    <select
                      value={cat.co_level || ''}
                      onChange={(e) => handleCategoryFieldChange(cat.category_id, 'co_level', e.target.value)}
                      className="w-full px-2 py-1.5 bg-white border border-slate-200 rounded-xl text-xs text-slate-700"
                    >
                      <option value="">Any</option>
                      {availableCOs.map((co) => (
                        <option key={co.code} value={co.code}>{co.code}</option>
                      ))}
                    </select>
                  </div>
                )}

                <div className="self-end pb-1">
                  <button
                    type="button"
                    onClick={() => handleRemoveCategory(cat.category_id)}
                    className="p-2 text-slate-400 hover:text-rose-500 hover:bg-rose-50 rounded-xl transition"
                    title="Remove Category"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {/* Questions per Bloom level (optional) */}
              {(() => {
                const slots = bloomSlotsFor(cat);
                const sum = bloomSum(cat);
                const isChoice = cat.has_internal_choice || cat.enable_internal_choice;
                const ok = sum === 0 || sum === slots;
                return (
                  <div className="pt-3 border-t border-slate-200/70">
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                      <label className="text-[10px] font-bold uppercase text-slate-500">
                        How many questions from each Bloom's level {isChoice ? '(per part (a)/(b) of the first question; the alternative question mirrors it)' : ''}
                      </label>
                      <div className="flex items-center gap-2 text-[11px]">
                        {sum === 0 ? (
                          <span className="text-slate-500">Not set: levels follow each question's CO</span>
                        ) : (
                          <span className={`font-bold ${ok ? 'text-emerald-700' : 'text-rose-600'}`}>
                            {sum} / {slots} {isChoice ? 'parts' : 'questions'} assigned{ok ? '' : ` (must equal ${slots})`}
                          </span>
                        )}
                        {sum > 0 && (
                          <button type="button" onClick={() => clearBloomCounts(cat.category_id)} className="text-slate-400 hover:text-indigo-600 underline">
                            Clear
                          </button>
                        )}
                      </div>
                    </div>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                      {PAPER_BLOOM_LEVELS.map((b) => (
                        <div key={b.code} className={`p-2 rounded-xl border bg-white ${ok ? 'border-slate-200' : 'border-rose-300'}`}>
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[11px] font-bold text-slate-700">{b.code} {b.name}</span>
                            <input
                              type="number"
                              min={0}
                              max={slots}
                              value={cat.bloom_distribution?.[b.code] ?? 0}
                              onChange={(e) => handleBloomCountChange(cat.category_id, b.code, e.target.value)}
                              className="w-14 px-2 py-1 border border-slate-200 rounded-lg text-xs font-bold text-center"
                              aria-label={`${cat.name}: number of ${b.code} ${b.name} questions`}
                            />
                          </div>
                          <p className="text-[9px] text-slate-400 mt-1 truncate" title={`Command verbs used for ${b.code}: ${BLOOM_VERBS[b.code].join(', ')}`}>
                            {BLOOM_VERBS[b.code].slice(0, 4).join(', ')}…
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                );
              })()}
            </div>
          ))}
        </div>
        {!bloomCountsValid && (
          <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs font-semibold text-rose-700 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" />
            For every category with Bloom-level counts, the counts must add up to its number of questions (or question pairs).
          </div>
        )}
      </div>

      {/* 3. DYNAMIC INTERNAL CHOICE CONFIGURATION (EITHER/OR QUESTIONS) */}
      <div className="bg-white border border-indigo-200/90 rounded-3xl p-6 shadow-sm space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-3 border-b border-indigo-100 gap-2">
          <div>
            <div className="flex items-center gap-2">
              <span className="p-1.5 bg-indigo-600 text-white rounded-xl">
                <GitFork className="w-4 h-4" />
              </span>
              <h3 className="text-sm font-extrabold text-slate-900">
                3. Dynamic Internal Choice Configuration (Either / Or Questions)
              </h3>
            </div>
            <p className="text-xs text-slate-500 mt-1">
              Configure Either/Or internal choices independently for each marks category (e.g. 5M, 10M, 15M, or custom).
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowFormatPreview(!showFormatPreview)}
            className="self-start sm:self-auto inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-indigo-700 bg-indigo-50 hover:bg-indigo-100 transition"
          >
            <Eye className="w-3.5 h-3.5" />
            <span>{showFormatPreview ? 'Hide Format Preview' : 'Show Format Preview'}</span>
          </button>
        </div>

        <div className="space-y-4">
          {categories.map((cat, catIdx) => {
            const isChoice = cat.has_internal_choice || cat.enable_internal_choice || false;
            const alts = 2; // Fixed strictly to 2 alternatives: Either (a) OR (b)
            const numMain = cat.num_main_questions || (cat.num_questions > 0 ? Math.floor(cat.num_questions / 2) : 4);
            const numAns = cat.num_answerable_questions !== undefined ? cat.num_answerable_questions : numMain;
            const printedCount = getCategoryPrintedQuestions(cat);
            const answerableMarks = getCategoryAnswerableMarks(cat);

            return (
              <div
                key={cat.category_id}
                className={`p-5 rounded-2xl border transition-all ${
                  isChoice
                    ? 'bg-gradient-to-r from-indigo-50/50 via-white to-purple-50/30 border-indigo-300 shadow-xs'
                    : 'bg-slate-50/80 border-slate-200'
                }`}
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-200/80">
                  <div className="flex items-center gap-3">
                    <span className="w-7 h-7 rounded-lg bg-indigo-600 text-white font-mono font-bold text-xs flex items-center justify-center shrink-0">
                      {catIdx + 1}
                    </span>
                    <div>
                      <h4 className="text-xs font-bold text-slate-900 flex items-center gap-2">
                        {cat.name}
                        <span className="px-2 py-0.5 rounded-md bg-indigo-100 text-indigo-800 font-extrabold text-[11px]">
                          {cat.marks_per_question} Marks / Q
                        </span>
                      </h4>
                      <p className="text-[11px] text-slate-500 font-medium mt-0.5">
                        {isChoice
                          ? `${numMain} Either/Or group(s): students answer EITHER Q(n) OR Q(n+1), each with parts (a) and (b) of ${cat.marks_per_question} marks (${2 * cat.marks_per_question} marks per question) = ${answerableMarks} Marks.`
                          : `Standard section: Students answer all ${cat.num_questions} questions without internal choice (${cat.num_questions * cat.marks_per_question} Marks).`}
                      </p>
                    </div>
                  </div>

                  {/* Enable / Disable Toggle */}
                  <div className="flex items-center gap-2 self-start sm:self-auto">
                    <label className="relative inline-flex items-center cursor-pointer">
                      <input
                        type="checkbox"
                        checked={isChoice}
                        onChange={(e) => handleToggleInternalChoice(cat.category_id, e.target.checked)}
                        className="sr-only peer"
                      />
                      <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-indigo-600"></div>
                      <span className="ml-2 text-xs font-bold text-slate-700">
                        {isChoice ? 'Internal Choice Enabled' : 'No Internal Choice'}
                      </span>
                    </label>
                  </div>
                </div>

                {/* Expanded Controls when Internal Choice is Enabled */}
                {isChoice ? (
                  <div className="pt-4 space-y-4">
                    <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
                      {/* 1. Number of Main Questions / Pairs */}
                      <div className="bg-white p-3.5 rounded-xl border border-indigo-200 shadow-2xs">
                        <label className="block text-[10px] font-bold uppercase tracking-wider text-indigo-900 mb-1">
                          1. Either/Or Groups <span className="text-rose-500">*</span>
                        </label>
                        <input
                          type="number"
                          min={1}
                          max={20}
                          value={numMain}
                          onChange={(e) =>
                            handleChoiceFieldChange(
                              cat.category_id,
                              'num_main_questions',
                              parseInt(e.target.value) || 1
                            )
                          }
                          className="w-full px-3 py-1.5 rounded-lg text-xs font-bold bg-indigo-50/50 border border-indigo-300 text-indigo-900 focus:bg-white focus:ring-1 focus:ring-indigo-500 text-center"
                        />
                        <p className="text-[10px] text-slate-500 mt-1">
                          e.g. 2 = Q11 or Q12, and Q13 or Q14
                        </p>
                      </div>

                      {/* 2. Number of Alternatives per Question (Strictly 2 Alternatives: Either (a) OR (b)) */}
                      <div className="bg-white p-3.5 rounded-xl border border-indigo-200 shadow-2xs">
                        <label className="block text-[10px] font-bold uppercase tracking-wider text-indigo-900 mb-1">
                          2. Alternatives per Pair <span className="text-rose-500">*</span>
                        </label>
                        <div className="w-full px-2 py-1.5 rounded-lg text-xs font-bold bg-indigo-50 border border-indigo-300 text-indigo-900 flex items-center justify-center gap-1.5 text-center">
                          <CheckCircle className="w-3.5 h-3.5 text-indigo-600 shrink-0" />
                          <span className="truncate">Q(n) (a)+(b) OR Q(n+1) (a)+(b)</span>
                        </div>
                        <p className="text-[10px] text-slate-500 mt-1 text-center font-medium">
                          Same CO for all four parts; Q(n+1) mirrors Q(n)
                        </p>
                      </div>

                      {/* 3. Number of Questions Students Must Answer */}
                      <div className="bg-white p-3.5 rounded-xl border border-indigo-200 shadow-2xs">
                        <label className="block text-[10px] font-bold uppercase tracking-wider text-indigo-900 mb-1">
                          3. Questions to Answer <span className="text-rose-500">*</span>
                        </label>
                        <input
                          type="number"
                          min={1}
                          max={numMain}
                          value={numAns}
                          onChange={(e) =>
                            handleChoiceFieldChange(
                              cat.category_id,
                              'num_answerable_questions',
                              parseInt(e.target.value) || 1
                            )
                          }
                          className="w-full px-3 py-1.5 rounded-lg text-xs font-bold bg-indigo-50/50 border border-indigo-300 text-indigo-900 focus:bg-white focus:ring-1 focus:ring-indigo-500 text-center"
                        />
                        <p className="text-[10px] text-slate-500 mt-1">
                          Student evaluated count (e.g. {numMain})
                        </p>
                      </div>

                      {/* 4. Marks per Question */}
                      <div className="bg-white p-3.5 rounded-xl border border-indigo-200 shadow-2xs">
                        <label className="block text-[10px] font-bold uppercase tracking-wider text-indigo-900 mb-1">
                          4. Marks per Part <span className="text-rose-500">*</span>
                        </label>
                        <input
                          type="number"
                          min={1}
                          value={cat.marks_per_question}
                          onChange={(e) =>
                            handleCategoryFieldChange(
                              cat.category_id,
                              'marks_per_question',
                              parseInt(e.target.value) || 1
                            )
                          }
                          className="w-full px-3 py-1.5 rounded-lg text-xs font-bold bg-indigo-50/50 border border-indigo-300 text-indigo-900 focus:bg-white focus:ring-1 focus:ring-indigo-500 text-center"
                        />
                        <p className="text-[10px] text-slate-500 mt-1">
                          Each of (a) and (b)
                        </p>
                      </div>
                    </div>

                    {/* Category Summary Audit Bar */}
                    <div className="flex flex-wrap items-center justify-between p-3 rounded-xl bg-indigo-100/60 border border-indigo-200 text-xs gap-2">
                      <div className="flex items-center gap-4">
                        <span className="font-semibold text-slate-700">
                          📄 Printed: <strong className="text-indigo-900 font-black">{printedCount} parts</strong> ({numMain} group(s) × 2 questions × parts (a), (b))
                        </span>
                        <span className="font-semibold text-slate-700">
                          ✍️ Answered: <strong className="text-indigo-900 font-black">{numMain} question(s) = {numMain * 2} parts</strong>
                        </span>
                      </div>
                      <div className="text-right">
                        <span className="text-slate-600 font-medium">Max Answerable Marks: </span>
                        <span className="font-black text-indigo-900 text-sm">
                          {numMain} × 2 × {cat.marks_per_question}M = {answerableMarks} Marks
                        </span>
                        <span className="text-[11px] text-indigo-600 ml-1.5 font-semibold">
                          (NOT {printedCount * cat.marks_per_question}M printed total)
                        </span>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="pt-2 text-xs text-slate-500 flex items-center gap-2">
                    <CheckCircle className="w-3.5 h-3.5 text-slate-400" />
                    <span>
                      Standard standalone format. All {cat.num_questions} questions will be evaluated for a total of{' '}
                      <strong>{cat.num_questions * cat.marks_per_question} Marks</strong>.
                    </span>
                  </div>
                )}

                {/* Optional sub-questions: every part except Part A */}
                {!isPartA(cat, catIdx) && (() => {
                  const keys = slotKeysFor(cat);
                  const start = firstNumberOf(catIdx);
                  const ok = subPartsOk(cat);
                  const pair = isPairStyle(cat);
                  const total = pair ? 2 * cat.marks_per_question : cat.marks_per_question;
                  const splitCount = keys.filter((k) => (cat.sub_parts || {})[k]).length;
                  return (
                    <div className="mt-4 pt-3 border-t border-slate-200/80 space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-[10px] font-bold uppercase tracking-wider text-slate-600">
                          {pair ? 'Sub-parts (optional): marks and Bloom level of parts (a) and (b) in each Either/Or question'
                            : 'Sub-questions (optional): split a question into (a) and (b)'}
                        </span>
                        <span className={`text-[11px] font-semibold ${ok ? 'text-slate-500' : 'text-rose-600'}`}>
                          {splitCount === 0
                            ? (pair ? `Default: (a) and (b) are ${cat.marks_per_question} marks each.` : 'No question is split: each question is one task with one Bloom keyword.')
                            : ok ? `${splitCount} ${pair ? 'pair(s) customised' : 'question(s) split'}` : `Parts must add up to ${total} marks`}
                        </span>
                      </div>
                      <div className="grid grid-cols-1 lg:grid-cols-2 gap-2">
                        {keys.map((key) => {
                          const pairNo = parseInt(key.replace(/^pair/, ''), 10);
                          const alt = pair ? '' : key.replace(/^\d+/, '');
                          const label = pair
                            ? `Q${start + (pairNo - 1) * 2} OR Q${start + (pairNo - 1) * 2 + 1}`
                            : `Q${start + pairNo - 1}${alt ? ` (${alt})` : ''}`;
                          const parts = (cat.sub_parts || {})[key];
                          const sum = (parts || []).reduce((a, p) => a + (Number(p.marks) || 0), 0);
                          const subLabel = (i: number) => (alt ? ['i', 'ii', 'iii', 'iv'][i] : ['a', 'b', 'c', 'd'][i]);
                          if (!parts) {
                            return (
                              <div key={key} className="flex items-center justify-between px-3 py-1.5 bg-white border border-slate-200 rounded-xl">
                                <span className="text-xs font-bold text-slate-700">{label} <span className="font-normal text-slate-400">
                                  · {pair ? `(a) ${cat.marks_per_question}M + (b) ${cat.marks_per_question}M` : `${cat.marks_per_question}M, single question`}</span></span>
                                <button type="button"
                                  onClick={() => {
                                    const a = Math.ceil(total / 2);
                                    const half = (m: number, b: string) => [{ marks: Math.ceil(m / 2), bloom: b }, { marks: m - Math.ceil(m / 2), bloom: b }];
                                    // Either/Or pair: (a) and (b) each start with one (i)/(ii) sub-split; it can be removed per part
                                    setSubParts(cat.category_id, key, pair
                                      ? [{ marks: a, bloom: 'L2', split: half(a, 'L2') }, { marks: total - a, bloom: 'L3', split: half(total - a, 'L3') }]
                                      : [{ marks: a, bloom: 'L2' }, { marks: total - a, bloom: 'L3' }]);
                                  }}
                                  className="inline-flex items-center gap-1 text-[11px] font-bold text-indigo-700 hover:text-indigo-900">
                                  <Plus className="w-3 h-3" /> {pair ? 'Set sub-parts' : 'Add sub-parts'}
                                </button>
                              </div>
                            );
                          }
                          return (
                            <div key={key} className={`px-3 py-2 bg-white border rounded-xl space-y-1.5 ${sum === total ? 'border-indigo-200' : 'border-rose-300'}`}>
                              <div className="flex items-center justify-between">
                                <span className="text-xs font-bold text-slate-800">{label}: {parts.length} parts, {sum}/{total}M{pair ? ' (the alternative mirrors it)' : ''}</span>
                                <div className="flex items-center gap-2">
                                  {!pair && parts.length < 4 && (
                                    <button type="button" onClick={() => setSubParts(cat.category_id, key, [...parts, { marks: 1, bloom: 'L2' }])}
                                      className="text-[11px] font-semibold text-indigo-700">+ part</button>
                                  )}
                                  <button type="button" onClick={() => setSubParts(cat.category_id, key, null)}
                                    className="text-[11px] font-semibold text-slate-500 hover:text-rose-600">Remove split</button>
                                </div>
                              </div>
                              {parts.map((p, i) => {
                                const setPart = (patch: Partial<SubPartSpec>) =>
                                  setSubParts(cat.category_id, key, parts.map((x, j) => j === i ? { ...x, ...patch } : x));
                                const split = p.split;
                                const splitSum = (split || []).reduce((a, s) => a + (Number(s.marks) || 0), 0);
                                return (
                                <div key={i} className="space-y-1">
                                <div className="flex items-center gap-2">
                                  <span className="w-7 text-xs font-mono font-bold text-indigo-700">({subLabel(i)})</span>
                                  <input type="number" min={1} max={total} value={p.marks}
                                    onChange={(e) => {
                                      const m = Math.max(0, parseInt(e.target.value, 10) || 0);
                                      // keep an existing (i)/(ii) split in step with the part's new marks
                                      setPart({ marks: m, split: split ? [{ ...split[0], marks: Math.ceil(m / 2) }, { ...split[1], marks: m - Math.ceil(m / 2) }] : undefined });
                                    }}
                                    className="w-14 px-2 py-1 border border-slate-200 rounded-lg text-xs font-bold text-center"
                                    aria-label={`${label} part ${subLabel(i)} marks`} />
                                  <span className="text-[11px] text-slate-500">marks</span>
                                  <select value={p.bloom}
                                    onChange={(e) => setPart({ bloom: e.target.value })}
                                    className="px-2 py-1 border border-slate-200 rounded-lg text-xs"
                                    aria-label={`${label} part ${subLabel(i)} Bloom level`}>
                                    {PAPER_BLOOM_LEVELS.map((b) => <option key={b.code} value={b.code}>{b.code} {b.name}</option>)}
                                  </select>
                                  {pair && !split && (
                                    <button type="button"
                                      onClick={() => setPart({ split: [{ marks: Math.ceil(p.marks / 2), bloom: p.bloom }, { marks: p.marks - Math.ceil(p.marks / 2), bloom: p.bloom }] })}
                                      className="text-[11px] font-semibold text-indigo-700 hover:text-indigo-900">+ split into (i), (ii)</button>
                                  )}
                                  {pair && split && (
                                    <button type="button" onClick={() => setPart({ split: undefined })}
                                      className="text-[11px] font-semibold text-slate-500 hover:text-rose-600">remove (i)/(ii)</button>
                                  )}
                                  {parts.length > 2 && (
                                    <button type="button" onClick={() => setSubParts(cat.category_id, key, parts.filter((_, j) => j !== i))}
                                      className="p-1 text-slate-400 hover:text-rose-600" title="Remove part"><Trash2 className="w-3 h-3" /></button>
                                  )}
                                </div>
                                {split && (
                                  <div className={`ml-9 pl-3 border-l-2 space-y-1 ${splitSum === Number(p.marks) ? 'border-indigo-200' : 'border-rose-300'}`}>
                                    {split.map((s, k) => (
                                      <div key={k} className="flex items-center gap-2">
                                        <span className="w-9 text-xs font-mono font-bold text-indigo-600">({subLabel(i)})({['i', 'ii'][k]})</span>
                                        <input type="number" min={1} max={p.marks} value={s.marks}
                                          onChange={(e) => setPart({ split: split.map((x, j) => j === k ? { ...x, marks: Math.max(0, parseInt(e.target.value, 10) || 0) } : x) })}
                                          className="w-14 px-2 py-1 border border-slate-200 rounded-lg text-xs font-bold text-center"
                                          aria-label={`${label} part ${subLabel(i)} (${['i', 'ii'][k]}) marks`} />
                                        <span className="text-[11px] text-slate-500">marks</span>
                                        <select value={s.bloom}
                                          onChange={(e) => setPart({ split: split.map((x, j) => j === k ? { ...x, bloom: e.target.value } : x) })}
                                          className="px-2 py-1 border border-slate-200 rounded-lg text-xs"
                                          aria-label={`${label} part ${subLabel(i)} (${['i', 'ii'][k]}) Bloom level`}>
                                          {PAPER_BLOOM_LEVELS.map((b) => <option key={b.code} value={b.code}>{b.code} {b.name}</option>)}
                                        </select>
                                      </div>
                                    ))}
                                    {splitSum !== Number(p.marks) && (
                                      <span className="text-[11px] font-semibold text-rose-600">(i) + (ii) must add up to {p.marks} marks</span>
                                    )}
                                  </div>
                                )}
                                </div>
                                );
                              })}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  );
                })()}
              </div>
            );
          })}
        </div>

        {/* Live Question-Paper Either/Or Format Preview */}
        {showFormatPreview && (
          <div className="p-4 bg-slate-900 text-slate-100 rounded-2xl space-y-3 font-mono text-xs">
            <div className="flex items-center justify-between pb-2 border-b border-slate-700 text-indigo-300">
              <span className="font-bold flex items-center gap-2">
                <Eye className="w-4 h-4" /> Live Format Preview (Preserved in Review, PDF, and DOCX)
              </span>
              <span className="text-[11px] text-slate-400 font-sans">
                Matches the institutional Either/Or format specification
              </span>
            </div>

            <div className="space-y-4 max-h-56 overflow-y-auto pr-2">
              {categories.map((cat, idx) => {
                const isChoice = cat.has_internal_choice || cat.enable_internal_choice || false;
                const alts = cat.alternatives_per_question || 2;
                const numMain = cat.num_main_questions || (cat.num_questions > 0 ? Math.floor(cat.num_questions / alts) : 2);
                const sectionLetter = String.fromCharCode(65 + idx);

                if (isChoice) {
                  return (
                    <div key={cat.category_id} className="space-y-2">
                      <div className="text-amber-400 font-bold border-b border-slate-800 pb-1">
                        SECTION {sectionLetter} – {cat.marks_per_question} MARKS EACH (INTERNAL CHOICE)
                      </div>
                      <div className="text-slate-400 text-[11px] italic">
                        Answer EITHER question of each pair, both parts (a) and (b). Each part carries {cat.marks_per_question} marks.
                      </div>
                      {Array.from({ length: Math.min(2, numMain) }).map((_, pIdx) => {
                        const qNum = 2 * pIdx + 1;
                        return (
                          <div key={pIdx} className="pl-2 border-l-2 border-indigo-500 space-y-1.5 py-1">
                            <p className="text-slate-200"><span className="text-indigo-400 font-bold">{qNum}. (a)</span> [question, CO x, level of (a)] ({cat.marks_per_question} Marks)</p>
                            <p className="text-slate-200"><span className="text-indigo-400 font-bold">&nbsp;&nbsp;&nbsp;&nbsp;(b)</span> [question, CO x, level of (b)] ({cat.marks_per_question} Marks)</p>
                            <p className="text-center font-bold text-amber-400 tracking-widest text-[11px]">OR</p>
                            <p className="text-slate-200"><span className="text-indigo-400 font-bold">{qNum + 1}. (a)</span> [same CO, same level and kind as {qNum}(a)] ({cat.marks_per_question} Marks)</p>
                            <p className="text-slate-200"><span className="text-indigo-400 font-bold">&nbsp;&nbsp;&nbsp;&nbsp;(b)</span> [same CO, same level and kind as {qNum}(b)] ({cat.marks_per_question} Marks)</p>
                          </div>
                        );
                      })}
                      {numMain > 2 && (
                        <p className="text-slate-500 text-[10px] pl-2 italic">
                          ... and {numMain - 2} more question pair(s) with (a) OR (b) alternatives.
                        </p>
                      )}
                    </div>
                  );
                } else {
                  return (
                    <div key={cat.category_id} className="space-y-1">
                      <div className="text-emerald-400 font-bold border-b border-slate-800 pb-1">
                        SECTION {sectionLetter} – {cat.name.toUpperCase()} (NO CHOICE)
                      </div>
                      <p className="text-slate-400 text-[11px] italic">
                        Answer ALL {cat.num_questions} questions. Each question carries {cat.marks_per_question} marks.
                      </p>
                      <p className="text-slate-300 pl-2">
                        1. [Direct short-answer question on syllabus concept] ({cat.marks_per_question} Marks)
                      </p>
                      <p className="text-slate-300 pl-2">
                        2. [Direct short-answer question on syllabus concept] ({cat.marks_per_question} Marks)
                      </p>
                      {cat.num_questions > 2 && (
                        <p className="text-slate-500 text-[10px] pl-2 italic">
                          ... through question {cat.num_questions}.
                        </p>
                      )}
                    </div>
                  );
                }
              })}
            </div>
          </div>
        )}
      </div>

      {/* 4. DYNAMIC MODULE-WISE QUESTION DISTRIBUTION MATRIX */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-bold text-slate-800">4. Module-Wise Question Distribution Matrix</h3>
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-extrabold bg-indigo-100 text-indigo-700 border border-indigo-200">
                Active Exam: {activeAssessment}
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              {isEndTerm(activeAssessment)
                ? <>The <strong>{activeAssessment}</strong> examination covers every module of the syllabus.</>
                : <>Modules are filtered by the COs that carry marks for <strong>{activeAssessment}</strong> in the pattern table.</>}
              Showing <strong>{activeModulesForExam.length} of {includedModules.length}</strong> available syllabus modules.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowMappingConfig(!showMappingConfig)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-indigo-700 bg-indigo-50 hover:bg-indigo-100 border border-indigo-200 transition"
            >
              <Sliders className="w-3.5 h-3.5" />
              <span>{showMappingConfig ? 'Hide Mapping Rules' : 'Configure Exam-Module Rules'}</span>
            </button>
          </div>
        </div>

        {/* Configurable Examination-to-Module Mapping Drawer/Panel */}
        {showMappingConfig && (
          <div className="p-4 bg-slate-50 border border-indigo-200 rounded-2xl space-y-3">
            <div className="flex items-center justify-between border-b border-slate-200 pb-2">
              <div className="flex items-center gap-2 text-indigo-900 font-bold text-xs">
                <Sliders className="w-4 h-4 text-indigo-600" />
                <span>Configure Permitted Modules per Examination Type</span>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleResetModuleMapping}
                  className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-semibold text-slate-600 hover:text-slate-800 bg-white border border-slate-200 rounded-lg hover:bg-slate-100 transition"
                >
                  <RotateCcw className="w-3 h-3" />
                  <span>Reset Defaults</span>
                </button>
              </div>
            </div>

            <p className="text-[11px] text-slate-500 leading-relaxed">
              {coDrivenModuleNumbers && (
                <span className="block mb-1 text-indigo-700 font-semibold">
                  {activeAssessment} currently follows the COs given marks in the pattern table (Modules {coDrivenModuleNumbers.join(', ')}). The rules below apply to an assessment with no CO marks.
                </span>
              )}
              Default institutional mapping: <strong>CA1 → Module 1 only; Mid Term → Modules 1 and 2; CA2 → Module 3 only; CA3 → Module 4 only; End Term → All available modules.</strong> Select checkboxes below to modify which extracted syllabus modules are tested for each assessment:
            </p>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 pt-1">
              {(DEFAULT_ASSESSMENT_COLUMNS.concat(
                Object.keys(examModuleMapping).filter((k) => !DEFAULT_ASSESSMENT_COLUMNS.includes(k))
              )).map((col) => {
                const currentRule = examModuleMapping[col];
                const isAll = currentRule === 'all' || !currentRule;
                const activeNums: number[] = isAll
                  ? includedModules.map((m) => m.module_number)
                  : Array.isArray(currentRule)
                  ? currentRule
                  : [];

                const isCurrentExam = col.toLowerCase() === activeAssessment.toLowerCase();

                return (
                  <div
                    key={col}
                    className={`p-3 rounded-xl border transition ${
                      isCurrentExam
                        ? 'bg-indigo-50/60 border-indigo-300 ring-1 ring-indigo-200'
                        : 'bg-white border-slate-200'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-2">
                      <span className={`text-xs font-bold ${isCurrentExam ? 'text-indigo-950 font-black' : 'text-slate-800'}`}>
                        {col} {isCurrentExam && <span className="text-[10px] text-indigo-600 ml-1">(Active)</span>}
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          const updated: Record<string, number[] | 'all'> = {
                            ...examModuleMapping,
                            [col]: isAll ? [1] : 'all',
                          };
                          handleSaveModuleMapping(updated);
                        }}
                        className={`text-[10px] font-bold px-2 py-0.5 rounded-md transition ${
                          isAll
                            ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                            : 'bg-slate-100 text-slate-700 hover:bg-slate-200 border border-slate-200'
                        }`}
                      >
                        {isAll ? 'All Modules' : 'Custom Subset'}
                      </button>
                    </div>

                    <div className="space-y-1 max-h-36 overflow-y-auto pr-1">
                      {includedModules.map((m) => {
                        const isChecked = activeNums.includes(m.module_number);
                        return (
                          <label
                            key={m.module_number}
                            className={`flex items-center gap-2 p-1.5 rounded-lg text-xs cursor-pointer transition ${
                              isChecked ? 'bg-indigo-50/80 text-indigo-900 font-semibold' : 'text-slate-500 hover:bg-slate-50'
                            }`}
                          >
                            <input
                              type="checkbox"
                              checked={isChecked}
                              disabled={isAll}
                              onChange={(e) => {
                                let newNums: number[];
                                if (e.target.checked) {
                                  newNums = [...activeNums, m.module_number].sort((a, b) => a - b);
                                } else {
                                  newNums = activeNums.filter((n) => n !== m.module_number);
                                }
                                const updated = {
                                  ...examModuleMapping,
                                  [col]: newNums,
                                };
                                handleSaveModuleMapping(updated);
                              }}
                              className="rounded text-indigo-600 focus:ring-indigo-500 w-3.5 h-3.5"
                            />
                            <span className="font-mono text-[11px] font-bold">M{m.module_number}:</span>
                            <span className="truncate text-[11px]">{m.module_name}</span>
                          </label>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>

            {mappingSaveSuccess && (
              <div className="flex items-center gap-2 p-2 bg-emerald-50 text-emerald-800 text-xs rounded-xl border border-emerald-200">
                <CheckCircle className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                <span>Examination-to-Module Mapping saved and synchronized with database!</span>
              </div>
            )}
          </div>
        )}

        {/* Matrix Table */}
        <div className="overflow-x-auto rounded-2xl border border-slate-200">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-100/80 text-slate-700 font-bold uppercase text-[10px] tracking-wider border-b border-slate-200">
              <tr>
                <th className="py-3 px-4">Active Module (Filtered for {activeAssessment})</th>
                {categories.map((cat) => (
                  <th key={cat.category_id} className="py-3 px-4 text-center">
                    <div>{cat.name}</div>
                    <div className="text-[10px] text-indigo-600 font-normal">
                      ({cat.marks_per_question}M × {getCategoryPrintedQuestions(cat)} Printed Qs)
                    </div>
                  </th>
                ))}
                <th className="py-3 px-4 text-center">Module Qs</th>
                <th className="py-3 px-4 text-right">Module Marks</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {activeModulesForExam.length === 0 ? (
                <tr>
                  <td colSpan={categories.length + 3} className="py-8 text-center text-slate-400">
                    No modules mapped to {activeAssessment}. Please configure module mapping or include modules.
                  </td>
                </tr>
              ) : (
                activeModulesForExam.map((m) => {
                  const modKey = getModKey(m);
                  const modTotalQuestions = categories.reduce(
                    (sum, cat) => sum + getModCount(cat, m),
                    0
                  );
                  const modTotalMarks = categories.reduce(
                    (sum, cat) => sum + getModCount(cat, m) * cat.marks_per_question,
                    0
                  );

                  return (
                    <tr key={modKey} className="hover:bg-slate-50/50">
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs font-extrabold px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200 shrink-0">
                            M{m.module_number}
                          </span>
                          <span className="font-bold text-slate-800">{m.module_name}</span>
                          {m.co_mapping && (
                            <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 font-mono font-bold shrink-0">
                              {m.co_mapping}
                            </span>
                          )}
                        </div>
                        {m.topics && (
                          <div className="text-[11px] text-slate-400 mt-0.5 truncate max-w-sm font-normal">
                            {m.topics}
                          </div>
                        )}
                      </td>
                      {categories.map((cat) => {
                        const count = getModCount(cat, m);
                        return (
                          <td key={cat.category_id} className="py-2 px-4 text-center">
                            <input
                              type="number"
                              min={0}
                              value={count}
                              onChange={(e) =>
                                handleModuleCountChange(
                                  cat.category_id,
                                  m.module_number,
                                  parseInt(e.target.value) || 0,
                                  m.id
                                )
                              }
                              className="w-16 p-1.5 text-center font-bold text-xs bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:ring-1 focus:ring-indigo-500"
                            />
                          </td>
                        );
                      })}
                      <td className="py-3 px-4 text-center font-bold text-slate-700">
                        {modTotalQuestions}
                      </td>
                      <td className="py-3 px-4 text-right font-black text-indigo-700">
                        {modTotalMarks} M
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
            <tfoot className="bg-slate-50 font-bold border-t border-slate-200">
              <tr>
                <td className="py-3 px-4 text-slate-700">
                  Total Configured:
                </td>
                {categories.map((cat) => {
                  const sumAllocated = activeModulesForExam.reduce(
                    (s, m) => s + getModCount(cat, m),
                    0
                  );
                  const expectedQ = getCategoryPrintedQuestions(cat);
                  const matches = sumAllocated === expectedQ;
                  return (
                    <td
                      key={cat.category_id}
                      className={`py-3 px-4 text-center ${matches ? 'text-indigo-700' : 'text-rose-600 font-black'}`}
                    >
                      {sumAllocated} / {expectedQ} Qs
                    </td>
                  );
                })}
                <td className="py-3 px-4 text-center text-slate-800">
                  {totalPrintedQuestions} Printed Total
                </td>
                <td className="py-3 px-4 text-right text-indigo-900 font-black">
                  {categories.reduce((acc, cat) => {
                    const activeCount = activeModulesForExam.reduce(
                      (s, m) => s + getModCount(cat, m),
                      0
                    );
                    return acc + (activeCount * cat.marks_per_question);
                  }, 0)} M
                </td>
              </tr>
            </tfoot>
          </table>
        </div>

        {/* Informative Filter Notice for Hidden Modules */}
        {includedModules.length > activeModulesForExam.length && (
          <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-600 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Info className="w-4 h-4 text-indigo-600 shrink-0" />
              <span>
                <strong>{includedModules.length - activeModulesForExam.length} module(s) hidden for {activeAssessment}:</strong>{' '}
                {includedModules
                  .filter((m) => !permittedModuleNumbers.includes(m.module_number))
                  .map((m) => `Module ${m.module_number} (${m.module_name})`)
                  .join(', ')}{' '}
                are excluded from question generation.
              </span>
            </div>
            <span className="text-[11px] font-semibold text-slate-500 shrink-0">
              Allocated 0 questions automatically
            </span>
          </div>
        )}
      </div>

      {/* 5. REAL-TIME MARKS CALCULATION & AUDIT SUMMARY */}
      <div className={`p-6 rounded-3xl border transition-all ${
        isMarksValid && moduleAllocationsMatch
          ? 'bg-emerald-50/70 border-emerald-300'
          : !isMarksValid
          ? 'bg-rose-50/70 border-rose-300'
          : 'bg-amber-50/70 border-amber-300'
      }`}>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start sm:items-center gap-3">
            {isMarksValid && moduleAllocationsMatch ? (
              <CheckCircle className="w-7 h-7 text-emerald-600 shrink-0 mt-0.5 sm:mt-0" />
            ) : (
              <AlertTriangle className={`w-7 h-7 shrink-0 mt-0.5 sm:mt-0 ${!isMarksValid ? 'text-rose-600' : 'text-amber-600'}`} />
            )}
            <div>
              <h4 className={`text-base font-extrabold ${
                isMarksValid && moduleAllocationsMatch
                  ? 'text-emerald-900'
                  : !isMarksValid
                  ? 'text-rose-900'
                  : 'text-amber-900'
              }`}>
                {isMarksValid && moduleAllocationsMatch
                  ? 'Examination Marks & Internal Choice Perfectly Balanced!'
                  : !isMarksValid
                  ? 'Examination Marks Discrepancy Detected'
                  : 'Module Matrix Allocation Incomplete'}
              </h4>
              <p className={`text-xs mt-1 ${
                isMarksValid && moduleAllocationsMatch
                  ? 'text-emerald-700'
                  : !isMarksValid
                  ? 'text-rose-700'
                  : 'text-amber-700'
              }`}>
                {!isMarksValid
                  ? `Configured questions yield ${calculatedTotalMarks} Maximum Answerable Marks (${marksDiscrepancy > 0 ? `+${marksDiscrepancy}M surplus` : `${marksDiscrepancy}M shortfall`}). Paper Target Total is set to ${targetTotalMarks} Marks. Please adjust question pairs or marks to balance.`
                  : !moduleAllocationsMatch
                  ? 'The sum of questions in each column of the Module Matrix must match the category printed question count.'
                  : `All sets will present ${totalPrintedQuestions} printed questions. Students will answer ${totalAnswerableQuestions} questions totaling exactly ${calculatedTotalMarks} Marks (${targetTotalMarks}M target).`}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-6 self-end sm:self-auto shrink-0 bg-white/80 p-3 rounded-2xl border border-slate-200">
            <div>
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block">Printed Qs</span>
              <span className="text-base font-extrabold text-slate-800">{totalPrintedQuestions}</span>
            </div>
            <div className="w-px h-8 bg-slate-200" />
            <div>
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block">Answerable Qs</span>
              <span className="text-base font-extrabold text-indigo-700">{totalAnswerableQuestions}</span>
            </div>
            <div className="w-px h-8 bg-slate-200" />
            <div>
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block">Max Marks</span>
              <span className={`text-xl font-black ${isMarksValid ? 'text-emerald-700' : 'text-rose-700'}`}>
                {calculatedTotalMarks} / {targetTotalMarks}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Action Buttons */}
      <div className="flex justify-between items-center pt-2">
        <button
          type="button"
          onClick={onBack}
          className="flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 transition"
        >
          <ArrowLeft className="w-4 h-4" /> Back to Modules
        </button>

        <button
          type="button"
          onClick={onGenerate}
          disabled={!isValidToGenerate}
          className="flex items-center gap-2 px-6 py-3 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl shadow-md shadow-indigo-200 transition disabled:opacity-50"
        >
          <Sparkles className="w-4 h-4" />
          <span>Generate {numSets} Distinct Question Paper Sets</span>
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
