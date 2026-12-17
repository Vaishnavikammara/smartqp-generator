import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiClient } from '../../api/client';
import {
  MarksCategoryConfig, SubjectCoursePlan, ExtractedCoursePlan
} from '../../types';
import { Step1UploadCoursePlan } from './Step1UploadCoursePlan';
import { Step2CourseDetails } from './Step2CourseDetails';
import { Step3ModuleSelection, ModuleItem } from './Step3ModuleSelection';
import { Step4ExamConfiguration } from './Step4ExamConfiguration';
import { Step5Generating } from './Step5Generating';
import { Check, ChevronRight } from 'lucide-react';

export const CreatePaperWizard: React.FC = () => {
  const navigate = useNavigate();
  const [currentStep, setCurrentStep] = useState(1);
  const [savedSubjects, setSavedSubjects] = useState<SubjectCoursePlan[]>([]);
  const [activeSubjectId, setActiveSubjectId] = useState<number | null>(null);
  const [syllabusConfirmed, setSyllabusConfirmed] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);

  // Extracted Course Plan State (Step 1 & Step 2)
  const [coursePlan, setCoursePlan] = useState<ExtractedCoursePlan>({
    institute_name: 'Presidency University',
    school_name: 'School of Computer Science and Engineering',
    department_name: 'Department of Computer Science & Engineering',
    program_name: 'B.Tech in Artificial Intelligence & Data Science',
    course_name: '',
    course_code: '',
    semester: 'Semester V',
    academic_year: '2025-2026',
    examination_name: 'End Semester Examination 2026',
    examination_type: 'End-Semester Examination',
    lecture_hours: 3,
    tutorial_hours: 0,
    practical_hours: 0,
    credits: 3,
    weightage: '100%',
    course_outcomes: [
      { code: 'CO1', description: 'Demonstrate fundamental principles and theoretical concepts.', bloom_level: 'Understand' },
      { code: 'CO2', description: 'Apply computational methods and system architectures to solve problems.', bloom_level: 'Apply' },
      { code: 'CO3', description: 'Analyze system constraints and evaluate technical solutions.', bloom_level: 'Analyze' },
      { code: 'CO4', description: 'Design and synthesize optimized components meeting institutional standards.', bloom_level: 'Create' },
    ],
    modules: [],
    missing_fields: [],
  });

  // Step 3: Modules State
  const [modules, setModules] = useState<ModuleItem[]>([]);

  // Step 4: Examination Parameters
  const [examName, setExamName] = useState('End Semester Final Examination 2026');
  const [examType, setExamType] = useState('End-Semester Examination');
  const [numSets, setNumSets] = useState(4);
  const [totalMarks, setTotalMarks] = useState(100);
  const [durationMinutes, setDurationMinutes] = useState(180);
  const [instructions, setInstructions] = useState(
    '1. Answer all questions.\n2. Figures to the right indicate full marks.\n3. Assume suitable data if necessary and state them clearly.'
  );
  const [similarityThreshold, setSimilarityThreshold] = useState(0.85);

  const [categories, setCategories] = useState<MarksCategoryConfig[]>([
    {
      category_id: 'cat_2m',
      name: 'Part A (Short Answer - 10Q x 2M = 20M)',
      question_type: 'short answer',
      marks_per_question: 2,
      num_questions: 10,
      module_distribution: {},
      difficulty: 'Easy',
      bloom_level: 'Remember',
      co_level: 'CO1',
      has_internal_choice: false,
      enable_internal_choice: false,
      num_main_questions: 10,
      alternatives_per_question: 2,
      num_answerable_questions: 10,
    },
    {
      category_id: 'cat_10m',
      name: 'Part B (Comprehensive Evaluation - 8Q x 10M = 80M)',
      question_type: 'descriptive',
      // 4 Either/Or pairs: Q11 (a)+(b) OR Q12 (a)+(b), ... = 16 printed parts, 8 x 10M answered
      marks_per_question: 10,
      num_questions: 16,
      module_distribution: {},
      difficulty: 'Medium',
      bloom_level: 'Evaluate',
      co_level: 'CO5',
      has_internal_choice: true,
      enable_internal_choice: true,
      choice_style: 'question_pair',
      num_main_questions: 4,
      alternatives_per_question: 2,
      num_answerable_questions: 4,
    },
  ]);

  const [selectedAssessment, setSelectedAssessment] = useState<string>('End Term');
  const [examinationPattern, setExaminationPattern] = useState<any>(null);

  const handleCOsChange = (updatedCOs: { code: string; description: string }[]) => {
    setCoursePlan((prev) => ({
      ...prev,
      course_outcomes: updatedCOs.map((co) => ({
        code: co.code,
        description: co.description,
        bloom_level: 'Understand',
      })),
    }));
  };

  const [generationError, setGenerationError] = useState<string | null>(null);

  useEffect(() => {
    apiClient.listSubjects().then((res) => setSavedSubjects(res.data)).catch(() => {});
  }, []);

  // Step 1: Course Plan Extracted
  const handlePlanExtracted = (extracted: ExtractedCoursePlan) => {
    setCoursePlan(extracted);
    setSyllabusConfirmed(false);
    setActiveSubjectId(null);
    if (extracted.examination_name) setExamName(extracted.examination_name);
    if (extracted.examination_type) setExamType(extracted.examination_type);

    // Populate modules
    const mods: ModuleItem[] = extracted.modules.map((m) => ({
      module_number: m.module_number,
      module_name: m.module_name,
      topics: m.topics,
      extracted_text: m.extracted_text,
      is_included: m.is_included !== false,
      additional_materials: [],
      topic_tree: m.topic_tree,
      co_mapping: m.co_mapping,
    }));
    setModules(mods);

    setCurrentStep(2);
  };

  // Quick fill from existing saved course plan
  const handleSelectExistingPlan = (s: SubjectCoursePlan) => {
    setActiveSubjectId(s.id);
    if (s.examination_pattern_json) {
      try {
        setExaminationPattern(JSON.parse(s.examination_pattern_json));
      } catch (e) {}
    }
    // NULL = saved before the confirm step existed; false = saved but never confirmed
    setSyllabusConfirmed(s.syllabus_confirmed !== false);
    setCoursePlan({
      institute_name: s.institute_name,
      school_name: s.school_name || '',
      department_name: s.department_name,
      program_name: s.program_name || '',
      course_name: s.subject_name || s.course_name,
      course_code: s.subject_code || '',
      semester: s.semester || 'Semester V',
      academic_year: s.academic_year || '2025-2026',
      examination_name: s.examination_name || 'End Semester Examination',
      examination_type: 'End-Semester Examination',
      lecture_hours: s.lecture_hours || 3,
      tutorial_hours: s.tutorial_hours || 0,
      practical_hours: s.practical_hours || 0,
      credits: s.credits || 3,
      weightage: s.weightage || '100%',
      course_outcomes: s.co_definitions ? JSON.parse(s.co_definitions) : [],
      modules: s.modules.map((m) => ({
        module_number: m.module_number,
        module_name: m.module_name,
        topics: m.topics || '',
        extracted_text: m.extracted_text,
        is_included: m.is_included,
        topic_tree: m.topic_tree_json ? JSON.parse(m.topic_tree_json) : undefined,
        co_mapping: m.co_mapping ? m.co_mapping.split(',').filter(Boolean) : [],
      })),
      missing_fields: [],
    });

    setModules(
      s.modules.map((m) => ({
        id: m.id,
        module_number: m.module_number,
        module_name: m.module_name,
        topics: m.topics || '',
        extracted_text: m.extracted_text,
        is_included: m.is_included,
        additional_materials: m.additional_materials ? JSON.parse(m.additional_materials) : [],
        topic_tree: m.topic_tree_json ? JSON.parse(m.topic_tree_json) : undefined,
        co_mapping: m.co_mapping ? m.co_mapping.split(',').filter(Boolean) : [],
      }))
    );

    setCurrentStep(3);
  };

  // Step 2: Faculty confirms the extracted syllabus -> Save as authoritative structure & advance to Step 3
  const handleConfirmCourseDetails = async () => {
    setConfirmError(null);
    try {
      // Step 2 edits (topic trees, names) live in coursePlan.modules
      const res = await apiClient.saveConfirmedPlan({
        ...coursePlan,
        id: activeSubjectId,
        subject_id: activeSubjectId,
        modules: coursePlan.modules,
        confirmed: true,
      });
      setActiveSubjectId(res.data.id);
      setSyllabusConfirmed(true);
      if (res.data.modules && res.data.modules.length > 0) {
        setModules(
          res.data.modules.map((m) => ({
            id: m.id,
            module_number: m.module_number,
            module_name: m.module_name,
            topics: m.topics || '',
            extracted_text: m.extracted_text,
            is_included: m.is_included,
            additional_materials: m.additional_materials ? JSON.parse(m.additional_materials) : [],
            topic_tree: m.topic_tree_json ? JSON.parse(m.topic_tree_json) : undefined,
            co_mapping: m.co_mapping ? m.co_mapping.split(',').filter(Boolean) : [],
          }))
        );
      }
      setCurrentStep(3);
    } catch (err: any) {
      console.error('Error saving course plan', err);
      setConfirmError(err.response?.data?.detail || err.message || 'Could not save the confirmed syllabus. Please try again.');
    }
  };

  // Step 4 -> Step 5: Execute AI Question Paper Generation
  const handleExecuteGeneration = async () => {
    setCurrentStep(5);
    setGenerationError(null);

    try {
      // Save confirmed plan with all latest module documents, uploaded files & topics
      const savedRes = await apiClient.saveConfirmedPlan({
        ...coursePlan,
        id: activeSubjectId,
        subject_id: activeSubjectId,
        modules: modules,
        confirmed: syllabusConfirmed,
        examination_pattern: examinationPattern,
      });
      const subjectId = savedRes.data.id;
      setActiveSubjectId(subjectId);

      // Normalize category module distributions to invariant module numbers (1..N)
      const normalizedCategories = categories.map((cat) => {
        const newDist: Record<string, number> = {};
        Object.entries(cat.module_distribution || {}).forEach(([k, v]) => {
          const count = Number(v) || 0;
          if (count <= 0) return;
          // Match by module_number
          const byNum = modules.find((m) => String(m.module_number) === String(k));
          if (byNum) {
            newDist[String(byNum.module_number)] = count;
            return;
          }
          // Match by id
          const byId = modules.find((m) => String(m.id) === String(k));
          if (byId) {
            newDist[String(byId.module_number)] = count;
            return;
          }
          newDist[k] = count;
        });
        return { ...cat, module_distribution: newDist };
      });

      // Generate Paper
      const genRes = await apiClient.generatePaper({
        subject_id: subjectId,
        examination_name: examName,
        examination_type: examType,
        assessment_type: selectedAssessment,
        duration_minutes: durationMinutes,
        num_sets: numSets,
        target_total_marks: totalMarks,
        categories: normalizedCategories,
        instructions: instructions,
        similarity_threshold: similarityThreshold,
        examination_pattern: examinationPattern,
      });

      // Redirect to review page
      navigate(`/papers/${genRes.data.id}`);
    } catch (err: any) {
      console.error('Generation error', err);
      setGenerationError(
        err.response?.data?.detail || err.message || 'Generation failed. Please try again.'
      );
    }
  };

  const stepLabels = [
    '1. Upload Course Plan',
    '2. Course Details & L-T-P-C',
    '3. Module Selection & Materials',
    '4. Examination Pattern',
    '5. AI Generation',
  ];

  return (
    <div className="max-w-5xl mx-auto space-y-8 animate-fade-in pb-12">
      {/* Wizard Header */}
      <div>
        <h1 className="text-2xl font-black text-slate-900 tracking-tight">
          Intelligent Question Paper Generator
        </h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Syllabus-grounded RAG pipeline with multi-set non-repetition, Bloom's Taxonomy tagging, and print-ready PDF export
        </p>
      </div>

      {/* Progress Steps Indicator */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs">
        <div className="flex items-center justify-between">
          {stepLabels.map((label, idx) => {
            const stepNum = idx + 1;
            const isCompleted = currentStep > stepNum;
            const isCurrent = currentStep === stepNum;

            return (
              <React.Fragment key={label}>
                <div className="flex items-center gap-2">
                  <div
                    className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition ${
                      isCompleted
                        ? 'bg-emerald-600 text-white'
                        : isCurrent
                        ? 'bg-indigo-600 text-white ring-4 ring-indigo-50 shadow-xs'
                        : 'bg-slate-100 text-slate-400'
                    }`}
                  >
                    {isCompleted ? <Check className="w-3.5 h-3.5 stroke-[3]" /> : stepNum}
                  </div>
                  <span
                    className={`text-xs hidden lg:inline font-semibold ${
                      isCurrent
                        ? 'text-indigo-600 font-bold'
                        : isCompleted
                        ? 'text-slate-800'
                        : 'text-slate-400'
                    }`}
                  >
                    {label}
                  </span>
                </div>
                {idx < stepLabels.length - 1 && (
                  <ChevronRight className="w-4 h-4 text-slate-300 hidden sm:block shrink-0" />
                )}
              </React.Fragment>
            );
          })}
        </div>
      </div>

      {/* STEP 1: Upload Course Plan */}
      {currentStep === 1 && (
        <Step1UploadCoursePlan
          onPlanExtracted={handlePlanExtracted}
          savedSubjects={savedSubjects}
          onSelectExistingPlan={handleSelectExistingPlan}
        />
      )}

      {/* STEP 2: Course Details & Structure */}
      {currentStep === 2 && (
        <Step2CourseDetails
          planData={coursePlan}
          onChangePlanData={setCoursePlan}
          onConfirm={handleConfirmCourseDetails}
          onBack={() => setCurrentStep(1)}
          confirmError={confirmError}
        />
      )}

      {/* STEP 3: Module Selection & Additional Materials */}
      {currentStep === 3 && (
        <Step3ModuleSelection
          modules={modules}
          onChangeModules={setModules}
          subjectId={activeSubjectId}
          onNext={() => setCurrentStep(4)}
          onBack={() => setCurrentStep(2)}
        />
      )}

      {/* STEP 4: Examination Pattern & Distribution Matrix */}
      {currentStep === 4 && (
        <Step4ExamConfiguration
          examName={examName}
          setExamName={setExamName}
          examType={examType}
          setExamType={setExamType}
          targetTotalMarks={totalMarks}
          setTargetTotalMarks={setTotalMarks}
          durationMinutes={durationMinutes}
          setDurationMinutes={setDurationMinutes}
          numSets={numSets}
          setNumSets={setNumSets}
          instructions={instructions}
          setInstructions={setInstructions}
          similarityThreshold={similarityThreshold}
          setSimilarityThreshold={setSimilarityThreshold}
          categories={categories}
          setCategories={setCategories}
          modules={modules}
          availableCOs={coursePlan.course_outcomes}
          subjectId={activeSubjectId}
          selectedAssessment={selectedAssessment}
          setSelectedAssessment={setSelectedAssessment}
          examinationPattern={examinationPattern}
          setExaminationPattern={setExaminationPattern}
          onCOsChange={handleCOsChange}
          onGenerate={handleExecuteGeneration}
          onBack={() => setCurrentStep(3)}
        />
      )}

      {/* STEP 5: AI Generation Progress */}
      {currentStep === 5 && (
        <Step5Generating
          numSets={numSets}
          totalMarks={totalMarks}
          subjectName={coursePlan.course_name || 'Examination Paper'}
          error={generationError}
          onRetry={handleExecuteGeneration}
        />
      )}
    </div>
  );
};
