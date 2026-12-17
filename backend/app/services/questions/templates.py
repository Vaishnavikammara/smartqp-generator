"""
Question template bank, organised by Bloom level (L1-L4) and marks band (2 / 5 / 10).

Every template starts each instruction with a command verb that the faculty's Bloom table
("Blooms Taxonomy - LoL HoL", Revised Bloom's Taxonomy action verbs) lists for that level:
  L1 Remembering   choose, define, find, how, label, list, match, name, recall, relate, select, show, tell, what, when, where, which, who, why
  L2 Understanding classify, compare, contrast, demonstrate, explain, extend, illustrate, infer, interpret, outline, relate, rephrase, show, summarize, translate
  L3 Applying      apply, build, choose, construct, develop, experiment with, identify, interview, make use of, model, organize, plan, select, solve, utilize
  L4 Analyzing     analyze, assume, categorize, classify, compare, contrast, discover, dissect, distinguish, divide, examine, inspect, list, simplify, survey, test for
(tests/test_templates.py checks every template against the table.)

Placeholders, filled from the confirmed syllabus:
  {t}  the topic (cleaned)        {s1} {s2} {s3}  its subtopics       {o}  a sibling topic
  {m}  the module's subject area   {task}  a realistic task for the course (gerund phrase)
  {d}  an application area (for "Applications / Case studies" topics)
Every template has exactly ONE Bloom keyword (one instruction) and no (a)/(b) parts: a question
is split into sub-questions only when the faculty asks for it in the paper configuration.
A template is used only when all its placeholders can be filled. Each has an id so the
engine can avoid repeating the same structure within a paper.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

# (id, band, level, kind, diagram, text, answer points)
T = Tuple[str, int, str, str, bool, str, List[str]]

CONCEPT: List[T] = [
    # Every template uses exactly ONE verb from the faculty's Bloom table (page 5 of "Blooms Taxonomy - LoL HoL"):
    #   L1 Remember   define, describe, identify, list, name, state, outline, tabulate, label, match, select, relate ...
    #   L2 Understand explain, describe, summarize, classify, compare, contrast, differentiate, distinguish, predict ...
    #   L3 Apply      apply, solve, use, calculate, demonstrate, illustrate, interpret, determine, examine, choose, sketch ...
    #   L4 Analyze    analyze, break down, categorize, compare, contrast, differentiate, distinguish, examine, infer, test ...
    # ------------------------------------------------------------------ 2 marks, L1
    ("c2_define", 2, "L1", "definition", False, "Define {t}, with one example.", ["definition of {t}", "example"]),
    ("c2_state", 2, "L1", "listing", False, "State any two features of {t}.", ["two features"]),
    ("c2_list", 2, "L1", "listing", False, "List the main components of {t}.", ["components"]),
    ("c2_name_subs", 2, "L1", "listing", False, "Name any two elements of {t}.", ["{s1}", "{s2}"]),
    ("c2_identify1", 2, "L1", "definition", False, "Identify the purpose of {s1} in {t}.", ["purpose of {s1}"]),
    ("c2_describe1", 2, "L1", "definition", False, "Describe {s1} in one or two sentences.", ["description of {s1}"]),
    ("c2_outline", 2, "L1", "explanation", False, "Outline the main steps involved in {t}.", ["ordered steps"]),
    ("c2_tabulate", 2, "L1", "comparison", False, "Tabulate any two differences between {s1} and {s2}.", ["{s1}", "{s2}"]),
    # ------------------------------------------------------------------ 2 marks, L2
    ("c2_explain", 2, "L2", "explanation", False, "Explain {t} briefly.", ["explanation of {t}"]),
    ("c2_summarize", 2, "L2", "explanation", False, "Summarize the purpose of {t}.", ["purpose of {t}"]),
    ("c2_differentiate", 2, "L2", "comparison", False, "Differentiate between {s1} and {s2}.", ["{s1}", "{s2}"]),
    ("c2_compare", 2, "L2", "comparison", False, "Compare {s1} and {s2} with respect to their purpose.", ["{s1}", "{s2}"]),
    ("c2_contrast", 2, "L2", "comparison", False, "Contrast {t} with {o}.", ["{t}", "{o}"]),
    ("c2_classify", 2, "L2", "listing", False, "Classify the types of {t}.", ["types"]),
    ("c2_predict", 2, "L2", "explanation", False, "Predict the effect on {t} if {s1} is removed.", ["effect of removing {s1}"]),
    ("c2_describe2", 2, "L2", "explanation", False, "Describe the role of {s1} in {t}.", ["role of {s1}"]),
    # ------------------------------------------------------------------ 2 marks, L3
    ("c2_apply", 2, "L3", "application", False, "Apply {t} to {task}, stating the expected output.", ["application", "output"]),
    ("c2_choose", 2, "L3", "application", False, "Choose between {s1} and {s2} for {task}, with one reason.", ["choice", "reason"]),
    ("c2_illustrate", 2, "L3", "application", False, "Illustrate {t} with a simple example.", ["example of {t}"]),
    # ------------------------------------------------------------------ 2 marks, L4
    ("c2_distinguish", 2, "L4", "analysis", False, "Distinguish between {s1} and {s2} in {t}.", ["{s1}", "{s2}"]),
    ("c2_examine", 2, "L4", "analysis", False, "Examine one limitation of {t}.", ["limitation"]),
    ("c2_infer", 2, "L4", "analysis", False, "Infer one consequence of leaving {s1} out of {t}.", ["consequence"]),
    # more short wordings so that every set can meet the faculty's per-level counts
    ("c2_paraphrase", 2, "L2", "explanation", False, "Paraphrase the idea of {t} in your own words.", ["idea of {t}"]),
    ("c2_explain_need", 2, "L2", "explanation", False, "Explain the need for {t} in one or two sentences.", ["need for {t}"]),
    ("c2_demonstrate", 2, "L3", "application", False, "Demonstrate {t} on a small example of your own.", ["small example"]),
    ("c2_determine", 2, "L3", "application", False, "Determine one suitable use of {t} in {d}.", ["use in {d}"]),
    ("c2_categorize", 2, "L4", "analysis", False, "Categorize {s1} and {s2} by the role each plays in {t}.", ["{s1}", "{s2}"]),
    ("c2_breakdown", 2, "L4", "analysis", False, "Break down {t} into its two main stages.", ["two stages"]),
    # ------------------------------------------------------------------ 5 marks, L1
    ("c5_describe1", 5, "L1", "explanation", False, "Describe {t} with a suitable example.", ["description", "example"]),
    ("c5_list", 5, "L1", "listing", False, "List the main components of {t}, with the function of each.", ["components", "functions"]),
    ("c5_outline", 5, "L1", "listing", False, "Outline the steps of {t} in the correct order, with the purpose of each step.", ["ordered steps", "purpose"]),
    ("c5_tabulate", 5, "L1", "comparison", False, "Tabulate the differences between {s1} and {s2} under at least four headings.", ["four differences"]),
    # ------------------------------------------------------------------ 5 marks, L2
    ("c5_explain_diag", 5, "L2", "explanation", True, "Explain {t} with a neat labelled diagram.", ["labelled diagram", "working"]),
    ("c5_explain_ex", 5, "L2", "explanation", False, "Explain how {t} works, with a suitable example.", ["working", "example"]),
    ("c5_compare", 5, "L2", "comparison", False, "Compare {s1} and {s2} with respect to purpose, working and limitations.", ["purpose", "working", "limitations"]),
    ("c5_differentiate", 5, "L2", "comparison", False, "Differentiate between {t} and {o}, giving one situation where each is preferred.", ["differences", "situations"]),
    ("c5_summarize", 5, "L2", "explanation", False, "Summarize how {t} works, including two of its limitations.", ["working", "two limitations"]),
    ("c5_classify", 5, "L2", "explanation", False, "Classify the types of {t}, with an example of each.", ["types", "examples"]),
    ("c5_describe2", 5, "L2", "explanation", False, "Describe the working of {t} step by step.", ["steps", "working"]),
    ("c5_predict", 5, "L2", "explanation", False, "Predict how {t} behaves when {s1} changes, with reasons.", ["behaviour", "reasons"]),
    # ------------------------------------------------------------------ 5 marks, L3
    ("c5_apply", 5, "L3", "application", False, "Apply {t} to {task}, showing each step and the expected output.", ["steps", "output"]),
    ("c5_solve", 5, "L3", "application", False, "Solve {task} using {t}, showing each step and the result it produces.", ["steps", "results"]),
    ("c5_demonstrate", 5, "L3", "application", False, "Demonstrate {t} on {task} with a small worked example.", ["worked example"]),
    ("c5_illustrate", 5, "L3", "application", False, "Illustrate how {s1} and {s2} work together in {t}, using a worked example.", ["{s1}", "{s2}", "worked example"]),
    ("c5_use", 5, "L3", "application", False, "Use {t} for {task}, showing the input, the processing and the output.", ["input", "processing", "output"]),
    ("c5_determine", 5, "L3", "application", False, "Determine suitable settings of {t} for {task}, with a reason for each setting.", ["settings", "reasons"]),
    ("c5_sketch", 5, "L3", "application", True, "Sketch the workflow of {t} for {task}, labelling the role of each block.", ["workflow", "roles"]),
    # ------------------------------------------------------------------ 5 marks, L4
    ("c5_analyze", 5, "L4", "analysis", False, "Analyze the strengths and limitations of {t} for {task}.", ["strengths", "limitations"]),
    ("c5_examine", 5, "L4", "analysis", False, "Examine how {s1} affects {s2} in {t}.", ["relationship", "effect"]),
    ("c5_distinguish", 5, "L4", "analysis", False, "Distinguish between {t} and {o}, with the conditions under which each should be used.", ["differences", "conditions"]),
    ("c5_categorize", 5, "L4", "analysis", False, "Categorize {s1}, {s2} and {s3} by the role each plays in {t}.", ["categories", "roles"]),
    ("c5_breakdown", 5, "L4", "analysis", False, "Break down {t} into its main parts, relating each part to the result it produces.", ["parts", "relationships"]),
    ("c5_infer", 5, "L4", "analysis", False, "Infer the most likely causes when {t} gives poor results for {task}.", ["causes"]),
    # ------------------------------------------------------------------ 10 marks, L1
    ("c10_describe", 10, "L1", "explanation", True, "Describe {t} in detail with a neat labelled diagram, covering each component and its purpose.", ["diagram", "components", "purpose"]),
    ("c10_outline", 10, "L1", "explanation", True, "Outline the complete working of {t} with a neat labelled diagram, including the role of each stage.", ["working", "diagram", "role of each stage"]),
    # ------------------------------------------------------------------ 10 marks, L2
    ("c10_explain_illustrate", 10, "L2", "explanation", True, "Explain {t} with a neat labelled diagram, covering the role of {s1} and {s2} with an example of each.", ["diagram", "{s1}", "{s2}"]),
    ("c10_compare", 10, "L2", "comparison", False, "Compare {s1} and {s2} in {t} with respect to purpose, working, advantages and limitations, with an example of each.", ["{s1}", "{s2}", "examples"]),
    ("c10_summarize", 10, "L2", "explanation", False, "Summarize the key ideas of {t}, including the role of {s1} and {s2} and one example of each.", ["key ideas", "{s1}", "{s2}"]),
    ("c10_contrast", 10, "L2", "comparison", False, "Contrast {t} with {o} in terms of working, strengths and limitations, giving an example where each is preferred.", ["{t}", "contrast with {o}", "examples"]),
    ("c10_explain_ex", 10, "L2", "explanation", False, "Explain the working of {t} with a worked example, covering two of its limitations and how they show up in practice.", ["working", "example", "two limitations"]),
    ("c10_classify", 10, "L2", "explanation", False, "Classify the main forms of {t}, with a short example of each and where it is used.", ["forms", "examples", "uses"]),
    ("c10_describe2", 10, "L2", "explanation", False, "Describe {t} in detail, covering how it works, where it is used and one of its limitations.", ["working", "uses", "limitation"]),
    ("c10_need", 10, "L2", "explanation", False, "Explain the need for {t}, how it works and where it is used, with a suitable example.", ["need", "working", "uses", "example"]),
    ("c10_review", 10, "L2", "explanation", False, "Review the development of {t}, covering its key ideas, its present uses and one open challenge.", ["key ideas", "present uses", "challenge"]),
    # ------------------------------------------------------------------ 10 marks, L3
    ("c10_apply", 10, "L3", "application", False, "Apply {t} to {task}, showing each step, the intermediate results and the final output.", ["steps", "intermediate results", "output"]),
    ("c10_demonstrate", 10, "L3", "application", False, "Demonstrate {t} on {task} with a complete worked example, showing the role of {s1} and {s2} at each step.", ["{s1}", "{s2}", "worked example"]),
    ("c10_solve", 10, "L3", "application", False, "Solve {task} using {t}, with the inputs and outputs of every step and the final result.", ["steps", "inputs and outputs", "result"]),
    ("c10_illustrate", 10, "L3", "application", True, "Illustrate the use of {t} for {task} with a neat labelled diagram, tracing one example input through every stage.", ["diagram", "trace"]),
    ("c10_use", 10, "L3", "application", False, "Use {t} to prepare a step-by-step solution for {task}, marking where errors can occur.", ["solution", "error points"]),
    ("c10_determine", 10, "L3", "application", False, "Determine how {t} should be configured for {task}, justifying each choice with its expected effect on the result.", ["configuration", "justification"]),
    # ------------------------------------------------------------------ 10 marks, L4
    ("c10_demonstrate_data", 10, "L3", "application", False, "Demonstrate {t} on a small dataset of your own, with the input, every intermediate step and the final output.", ["dataset", "intermediate steps", "output"]),
    ("c10_illustrate_case", 10, "L3", "application", False, "Illustrate how {t} works on {task}, with a worked example that traces one input from start to finish.", ["worked example", "trace"]),
    ("c10_analyze", 10, "L4", "analysis", False, "Analyze the strengths and limitations of {t} for {task}, with the reason behind each one.", ["strengths", "limitations", "reasons"]),
    ("c10_distinguish", 10, "L4", "analysis", False, "Distinguish between {t} and {o} with respect to working, cost and accuracy, concluding which suits {task} better.", ["differences", "suitability"]),
    ("c10_categorize", 10, "L4", "analysis", False, "Categorize {s1}, {s2} and {s3} by their role in {t}, including how they interact and what fails if one is missing.", ["categories", "interactions", "failure"]),
    ("c10_examine", 10, "L4", "analysis", False, "Examine how {t} handles {task}, covering where it can fail and how {s1} can reduce these failures.", ["failure points", "{s1}"]),
    ("c10_breakdown", 10, "L4", "analysis", False, "Break down the internal working of {t} into its main parts, and the part that most affects the result for {task}.", ["parts", "critical part"]),
    ("c10_appraise", 10, "L4", "analysis", False, "Appraise the assumptions behind {t}, and what happens to {task} when each assumption fails.", ["assumptions", "failure effects"]),
]

# Templates that read badly when the topic is an activity ("Setting up environments", "Designing with X").
NOT_FOR_ACTIVITY = {"c2_define", "c2_state", "c2_list", "c2_name_subs", "c5_list", "c2_classify", "c5_classify", "c10_classify",
                    "c2_contrast", "c5_differentiate", "c5_distinguish", "c10_contrast", "c10_distinguish", "c5_explain_diag",
                    "c10_explain_illustrate", "c2_illustrate", "c2_summarize", "c10_explain_ex", "c10_describe", "c10_outline",
                    "c10_need", "c10_review", "c10_describe2"}

# "Outline the steps of X" needs X to be a process; "Classify the types of X" needs X to be a family of things.
PROCESS_ONLY = {"c2_outline", "c5_outline", "c5_describe2", "c10_outline"}
FAMILY_ONLY = {"c2_classify", "c5_classify", "c10_classify"}
# A problem (underfitting, vanishing gradients, deadlock) has causes and remedies, not a purpose or uses.
NOT_FOR_PROBLEM = {"c2_summarize", "c2_apply", "c2_choose", "c5_apply", "c5_solve", "c5_demonstrate", "c5_use", "c5_determine",
                   "c5_sketch", "c10_apply", "c10_demonstrate", "c10_solve", "c10_illustrate", "c10_use", "c10_determine",
                   "c2_define", "c2_list"}

# Topics such as "Applications" or "Case studies" whose items are application areas.
APPLICATION: List[T] = [
    ("a2_name", 2, "L1", "listing", False, "Name one application of {m} in {d}.", ["application in {d}"]),
    ("a2_identify", 2, "L1", "listing", False, "Identify one task in {d} that {m} can automate.", ["task in {d}"]),
    ("a2_explain", 2, "L2", "explanation", False, "Explain one benefit of using {m} in {d}.", ["benefit in {d}"]),
    ("a2_illustrate", 2, "L3", "application", False, "Illustrate the use of {m} in {d} with one example.", ["example in {d}"]),
    ("a2_distinguish", 2, "L4", "analysis", False, "Distinguish between the needs of {m} in {d} and in {d2}.", ["{d}", "{d2}"]),
    ("a5_explain", 5, "L2", "explanation", False, "Explain how {m} is used in {d}, with one complete example.", ["use in {d}", "example"]),
    ("a5_compare", 5, "L2", "comparison", False, "Compare how {m} is applied in {d} and in {d2}.", ["{d}", "{d2}"]),
    ("a5_apply", 5, "L3", "application", False, "Apply {m} to a task in {d}, with the components needed and the steps they follow.", ["components", "steps"]),
    ("a5_demonstrate", 5, "L3", "application", False, "Demonstrate the use of {m} in {d}, from the input data to the final action.", ["data to action"]),
    ("a5_analyze", 5, "L4", "analysis", False, "Analyze the main challenges of using {m} in {d}, and how each could be reduced.", ["challenges", "mitigation"]),
    ("a10_l2", 10, "L2", "explanation", False, "Compare how {m} is applied in {d} and in {d2}, covering the data used, the methods, the benefits and the limits.", ["{d}", "{d2}"]),
    ("a10_l3", 10, "L3", "application", True, "Illustrate a complete workflow for one task in {d} that suits {m}, tracing one example step by step.", ["task", "workflow", "trace"]),
    ("a10_l4", 10, "L4", "analysis", False, "Analyze the risks of using {m} in {d}, including which of them also arise in {d2} and why.", ["risks", "comparison"]),
]

# Topics that name an ASPECT of something ("Evolution of AI", "Definition and History of AI", "Impact of AI on
# employment", "Ethical issues in AI", "Social, Ethical, and Economic Effects of AI"). They cannot be defined,
# built or traced step by step; they are explained, illustrated, examined. {T} is the topic with "the".
ASPECT: List[T] = [
    ("x2_list", 2, "L1", "listing", False, "List any two points about {T}.", ["two points"]),
    ("x2_state", 2, "L1", "definition", False, "State the meaning of {T}.", ["meaning"]),
    ("x2_name", 2, "L1", "listing", False, "Name two real-world examples related to {T}.", ["two examples"]),
    ("x2_outline", 2, "L1", "explanation", False, "Outline {T}.", ["outline"]),
    ("x2_explain", 2, "L2", "explanation", False, "Explain {T} briefly.", ["explanation"]),
    ("x2_summarize", 2, "L2", "explanation", False, "Summarize {T} in two sentences.", ["summary"]),
    ("x2_describe", 2, "L2", "explanation", False, "Describe {T} with one example.", ["example"]),
    ("x2_illustrate", 2, "L3", "application", False, "Illustrate one real-world example of {T}.", ["example"]),
    ("x2_examine", 2, "L4", "analysis", False, "Examine one consequence of {T}.", ["consequence"]),
    # more short wordings so that every set can meet the faculty's per-level counts on these topics
    ("x2_define", 2, "L1", "definition", False, "Define {T} in one sentence.", ["definition"]),
    ("x2_identify", 2, "L1", "listing", False, "Identify two groups of people affected by {T}.", ["two groups"]),
    ("x2_tabulate", 2, "L1", "comparison", False, "Tabulate two benefits and two concerns of {T}.", ["two benefits", "two concerns"]),
    ("x2_paraphrase", 2, "L2", "explanation", False, "Paraphrase the main idea of {T} in your own words.", ["main idea"]),
    ("x2_explain_why", 2, "L2", "explanation", False, "Explain why {T} matters in real-world AI systems.", ["why it matters"]),
    ("x2_review", 2, "L2", "explanation", False, "Review one recent development related to {T}.", ["one development"]),
    ("x2_predict", 2, "L2", "explanation", False, "Predict one likely effect of {T} over the next five years.", ["likely effect"]),
    ("x2_apply", 2, "L3", "application", False, "Apply {T} to one decision taken by a hospital or a bank.", ["decision", "how it applies"]),
    ("x2_demonstrate", 2, "L3", "application", False, "Demonstrate {T} with one short case from daily life.", ["short case"]),
    ("x2_infer", 2, "L4", "analysis", False, "Infer one risk that arises if {T} is ignored.", ["risk"]),
    ("x5_list", 5, "L1", "listing", False, "List the main points of {T}, with one line on each.", ["main points"]),
    ("x5_explain", 5, "L2", "explanation", False, "Explain {T} with suitable examples.", ["explanation", "examples"]),
    ("x5_summarize", 5, "L2", "explanation", False, "Summarize {T}, with an example for each point.", ["points", "examples"]),
    ("x5_views", 5, "L2", "explanation", False, "Explain {T} from the point of view of a student, an employer and a citizen.", ["three viewpoints"]),
    ("x5_apply", 5, "L3", "application", False, "Apply your understanding of {T} to a real situation of your choice, with two examples.", ["situation", "two examples"]),
    ("x5_illustrate", 5, "L3", "application", False, "Illustrate {T} using a familiar product or service, with a reason for each point.", ["product or service", "reasons"]),
    ("x5_demonstrate", 5, "L3", "application", False, "Demonstrate {T} with two examples from everyday life.", ["two examples"]),
    ("x5_interpret", 5, "L3", "application", False, "Interpret {T} for a small business, with two examples.", ["small business", "examples"]),
    ("x5_prepare", 5, "L3", "application", False, "Prepare a short note on {T} for a non-technical manager, with two examples.", ["note", "examples"]),
    ("x5_analyze", 5, "L4", "analysis", False, "Analyze {T}, with the cause and the effect of each point.", ["causes", "effects"]),
    ("x5_examine", 5, "L4", "analysis", False, "Examine {T}, with one argument for and one against each point.", ["arguments for", "arguments against"]),
    ("x10_describe", 10, "L1", "explanation", False, "Describe the main points of {T}, with how each one matters in practice.", ["points", "importance"]),
    ("x10_explain", 10, "L2", "explanation", False, "Explain {T} in detail, with a suitable example for each point.", ["points", "examples"]),
    ("x10_summarize", 10, "L2", "explanation", False, "Summarize {T} with real-world examples, covering at least four points.", ["four points", "examples"]),
    ("x10_review", 10, "L2", "explanation", False, "Review {T}, covering its key points with an example for each.", ["key points", "examples"]),
    ("x10_describe2", 10, "L2", "explanation", False, "Describe {T} in detail, with a real-world example for each point.", ["points", "examples"]),
    ("x10_classify", 10, "L2", "explanation", False, "Classify the main points of {T} into two or three groups of your own, with an example for each group.", ["groups", "examples"]),
    ("x10_compare", 10, "L2", "comparison", False, "Compare two different viewpoints on {T}, with one real-world example supporting each viewpoint.", ["two viewpoints", "examples"]),
    ("x10_predict", 10, "L2", "explanation", False, "Predict how {T} may change over the next decade, with a reason and an example for each change.", ["changes", "reasons", "examples"]),
    ("x10_paraphrase", 10, "L2", "explanation", False, "Paraphrase the main ideas of {T} for a non-technical reader, with a real-world example for each idea.", ["main ideas", "examples"]),
    ("x10_contrast", 10, "L2", "comparison", False, "Contrast the benefits and the risks of {T}, with two examples of each from different sectors.", ["benefits", "risks", "examples"]),
    ("x10_apply", 10, "L3", "application", False, "Apply your understanding of {T} to a real organisation of your choice, showing where each point appears and what it changes.", ["organisation", "points", "changes"]),
    ("x10_illustrate", 10, "L3", "application", False, "Illustrate {T} with two real-world cases, showing what each case reveals.", ["two cases", "insights"]),
    ("x10_demonstrate", 10, "L3", "application", False, "Demonstrate {T} through a case study of an organisation of your choice, covering at least four points.", ["case study", "four points"]),
    ("x10_interpret", 10, "L3", "application", False, "Interpret {T} for an industry of your choice, with the effect of each point on that industry.", ["industry", "effects"]),
    ("x10_determine", 10, "L3", "application", False, "Determine which points of {T} matter most for a hospital, a bank and a school, with a reason for each.", ["three settings", "reasons"]),
    ("x10_prepare", 10, "L3", "application", False, "Prepare a short briefing on {T} for a company's management, covering the key points with an example of each.", ["briefing", "examples"]),
    ("x10_use", 10, "L3", "application", False, "Use three real-world cases to bring out {T}, with the lesson each case teaches.", ["three cases", "lessons"]),
    ("x10_analyze", 10, "L4", "analysis", False, "Analyze {T}, covering how each point affects individuals, organisations and society.", ["individuals", "organisations", "society"]),
    ("x10_examine", 10, "L4", "analysis", False, "Examine {T} critically, with the evidence for each point and its limitations.", ["evidence", "limitations"]),
    ("x10_breakdown", 10, "L4", "analysis", False, "Break down {T} into its main points, relating each one to its cause and its effect.", ["points", "causes", "effects"]),
    ("x10_debate", 10, "L4", "analysis", False, "Debate {T}, with two arguments for and two against, and the conclusion you reach.", ["arguments", "conclusion"]),
]

_PH = re.compile(r"\{(\w+)\}")


def fill(text: str, ctx: Dict[str, str]) -> Optional[str]:
    names = set(_PH.findall(text))
    if any(not ctx.get(n) for n in names):
        return None
    out = text
    for n in names:
        out = out.replace("{" + n + "}", ctx[n])
    out = out[:1].upper() + out[1:]
    return re.sub(r"\s+", " ", out)


def candidates(ctx: Dict[str, str], band: int, level: Optional[str], application: bool = False) -> List[Dict[str, Any]]:
    """Filled templates for a band, all levels (the engine scores them against the target level)."""
    bank = APPLICATION if application else (ASPECT if ctx.get("aspect") else CONCEPT)
    out = []
    for tid, b, lvl, kind, diag, text, pts in bank:
        if b != band:
            continue
        if ctx.get("activity") and tid in NOT_FOR_ACTIVITY:
            continue
        if ctx.get("problem") and tid in NOT_FOR_PROBLEM:
            continue
        if tid in PROCESS_ONLY and not ctx.get("process"):
            continue
        if tid in FAMILY_ONLY and not ctx.get("family"):
            continue
        q = fill(text, ctx)
        if not q:
            continue
        points = [p for p in (fill(x, ctx) or "" for x in pts) if p]
        out.append({"template": tid, "level": lvl, "kind": kind, "diagram_required": diag,
                    "question_text": q, "answer_points": points})
    return out
