import React, { useState, useEffect } from 'react';
import { Modal } from './Modal';
import { Question } from '../types';
import { apiClient } from '../api/client';
import { FigureDataEditor } from './FigureDataEditor';
import {
  Brain,
  Cpu,
  Layers,
  Sparkles,
  Code,
  Save,
  Trash2,
  RefreshCw,
  Sliders,
  CheckCircle,
  HelpCircle,
  Upload,
  GitBranch,
  Network,
  Binary,
  Database,
  Server,
  Activity,
  LineChart
} from 'lucide-react';

interface DiagramEditorModalProps {
  isOpen: boolean;
  onClose: () => void;
  question: Question | null;
  onDiagramUpdated: (updatedQuestion: Question) => void;
}

export type PresetType =
  | 'flowchart'
  | 'tree'
  | 'graph'
  | 'logic_gate'
  | 'er'
  | 'system_arch'
  | 'state_machine'
  | 'curve'
  | 'adam'
  | 'backprop'
  | 'perceptron'
  | 'cnn'
  | 'mlp'
  | 'custom';

export const DiagramEditorModal: React.FC<DiagramEditorModalProps> = ({
  isOpen,
  onClose,
  question,
  onDiagramUpdated,
}) => {
  const [activeCategory, setActiveCategory] = useState<'all' | 'ai' | 'algo' | 'ds' | 'hardware' | 'db_systems' | 'custom'>('all');
  const [activePreset, setActivePreset] = useState<PresetType>('adam');
  const [svgContent, setSvgContent] = useState<string>('');
  const [caption, setCaption] = useState<string>('');
  const [isSaving, setIsSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  // 'data': figure drawn from editable data (generated figures, or a new one); 'preset': preset/custom SVG
  const [mode, setMode] = useState<'data' | 'preset'>('data');
  useEffect(() => {
    if (question) setMode(question.figure_json || !question.diagram_svg ? 'data' : 'preset');
  }, [question?.id]);

  // Form parameters for presets
  const [flowchartParams, setFlowchartParams] = useState({
    title: 'Algorithm Control Flowchart',
    condition: 'Is N > 1?',
    process_yes: 'Sum = Sum + N; N = N - 1',
    process_no: 'Return Sum',
  });

  const [treeParams, setTreeParams] = useState({
    root: '50',
    left: '30',
    right: '70',
    ll: '20',
    lr: '40',
    rl: '60',
    rr: '80',
  });

  const [adamParams, setAdamParams] = useState({
    w_init: '1.0',
    lr: '0.1',
    beta1: '0.9',
    beta2: '0.999',
    g1: '0.2',
    g2: '0.1',
  });

  const [backpropParams, setBackpropParams] = useState({
    w1: '0.5',
    w2: '-0.5',
    x: '1.0',
    t: '0.0',
    lr: '0.5',
  });

  const [cnnParams, setCnnParams] = useState({
    W: '32',
    F: '5',
    S: '1',
    P: '0',
    C: '3',
    K: '16',
  });

  // Initialize modal state when opened
  useEffect(() => {
    if (!question) return;

    if (question.diagram_svg) {
      setSvgContent(question.diagram_svg);
      setCaption(question.diagram_caption || 'Figure: Technical Architecture & Flow');

      const low = (question.question_text || '').toLowerCase();
      if (low.includes('flowchart') || low.includes('flow chart')) setActivePreset('flowchart');
      else if (low.includes('tree') || low.includes('bst')) setActivePreset('tree');
      else if (low.includes('graph') || low.includes('dijkstra')) setActivePreset('graph');
      else if (low.includes('gate') || low.includes('adder') || low.includes('circuit')) setActivePreset('logic_gate');
      else if (low.includes('er diagram') || low.includes('entity relationship')) setActivePreset('er');
      else if (low.includes('architecture') || low.includes('3-tier')) setActivePreset('system_arch');
      else if (low.includes('dfa') || low.includes('nfa') || low.includes('state')) setActivePreset('state_machine');
      else if (low.includes('curve') || low.includes('plot')) setActivePreset('curve');
      else if (low.includes('adam')) setActivePreset('adam');
      else if (low.includes('backprop')) setActivePreset('backprop');
      else if (low.includes('perceptron')) setActivePreset('perceptron');
      else if (low.includes('convolv') || low.includes('filter')) setActivePreset('cnn');
      else if (low.includes('mlp') || low.includes('feedforward')) setActivePreset('mlp');
      else setActivePreset('custom');
    } else {
      const low = (question.question_text || '').toLowerCase();
      if (low.includes('flowchart') || low.includes('flow chart')) {
        setActivePreset('flowchart');
        generatePreset('flowchart');
      } else if (low.includes('tree') || low.includes('bst') || low.includes('binary search')) {
        setActivePreset('tree');
        generatePreset('tree');
      } else if (low.includes('graph') || low.includes('dijkstra') || low.includes('spanning')) {
        setActivePreset('graph');
        generatePreset('graph');
      } else if (low.includes('gate') || low.includes('adder') || low.includes('circuit')) {
        setActivePreset('logic_gate');
        generatePreset('logic_gate');
      } else if (low.includes('er diagram') || low.includes('entity relationship')) {
        setActivePreset('er');
        generatePreset('er');
      } else if (low.includes('architecture') || low.includes('3-tier')) {
        setActivePreset('system_arch');
        generatePreset('system_arch');
      } else if (low.includes('dfa') || low.includes('nfa') || low.includes('state')) {
        setActivePreset('state_machine');
        generatePreset('state_machine');
      } else if (low.includes('curve') || low.includes('plot')) {
        setActivePreset('curve');
        generatePreset('curve');
      } else if (low.includes('adam')) {
        setActivePreset('adam');
        generatePreset('adam');
      } else if (low.includes('backprop')) {
        setActivePreset('backprop');
        generatePreset('backprop');
      } else if (low.includes('perceptron')) {
        setActivePreset('perceptron');
        generatePreset('perceptron');
      } else if (low.includes('convolv') || low.includes('filter') || low.includes('pooling')) {
        setActivePreset('cnn');
        generatePreset('cnn');
      } else {
        setActivePreset('flowchart');
        generatePreset('flowchart');
      }
    }
  }, [question, isOpen]);

  // Generate preset by calling backend
  const generatePreset = async (preset: PresetType) => {
    if (!question || preset === 'custom') return;
    setIsSaving(true);
    setErrorMsg(null);
    try {
      let params: any = {};
      let cap = '';
      if (preset === 'flowchart') {
        params = flowchartParams;
        cap = 'Figure: Algorithmic Decision & Iteration Control Flow';
      } else if (preset === 'tree') {
        params = treeParams;
        cap = 'Figure: Binary Search Tree (BST) Node Hierarchy';
      } else if (preset === 'graph') {
        cap = 'Figure: Weighted Directed Graph Topology';
      } else if (preset === 'logic_gate') {
        cap = 'Figure: Digital Logic Full Adder Circuit Schematic';
      } else if (preset === 'er') {
        cap = 'Figure: Database Entity-Relationship (ER) Schema';
      } else if (preset === 'system_arch') {
        cap = 'Figure: 3-Tier Enterprise Client-Server Architecture';
      } else if (preset === 'state_machine') {
        cap = 'Figure: Deterministic Finite Automaton (DFA) State Transition';
      } else if (preset === 'curve') {
        cap = 'Figure: Sigmoid Activation / Loss Optimization Curve';
      } else if (preset === 'adam') {
        params = adamParams;
        cap = `Figure: Adam Optimizer Momentum & Parameter Update Computational Graph (w₀=${adamParams.w_init}, η=${adamParams.lr})`;
      } else if (preset === 'backprop') {
        params = backpropParams;
        cap = `Figure: Backpropagation Forward Activations & Error Gradients (w₁=${backpropParams.w1}, w₂=${backpropParams.w2})`;
      } else if (preset === 'perceptron') {
        cap = 'Figure: Artificial Neuron (Perceptron) Weighted Summation & Activation Threshold';
      } else if (preset === 'cnn') {
        params = cnnParams;
        cap = `Figure: 2D Convolutional Spatial Transformation (${cnnParams.W}x${cnnParams.W} Input, ${cnnParams.F}x${cnnParams.F} Filter)`;
      } else {
        cap = 'Figure: Multi-Layer Perceptron (MLP) Neural Network Topology';
      }

      const res = await apiClient.generateQuestionDiagramPreset(question.id, {
        preset,
        params,
        caption: cap,
      });

      setSvgContent(res.data.diagram_svg || '');
      setCaption(res.data.diagram_caption || cap);
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Failed to generate diagram preset.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleSaveDiagram = async () => {
    if (!question) return;
    setIsSaving(true);
    setErrorMsg(null);
    try {
      const res = await apiClient.updateQuestionDiagram(question.id, {
        diagram_svg: svgContent,
        diagram_caption: caption,
      });
      onDiagramUpdated(res.data);
      onClose();
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Failed to save diagram.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleDeleteDiagram = async () => {
    if (!question) return;
    if (!window.confirm('Are you sure you want to remove the diagram from this question?')) return;
    setIsSaving(true);
    setErrorMsg(null);
    try {
      const res = await apiClient.deleteQuestionDiagram(question.id);
      setSvgContent('');
      setCaption('');
      onDiagramUpdated(res.data);
      onClose();
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Failed to remove diagram.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.name.endsWith('.svg') && file.type !== 'image/svg+xml') {
      alert('Please upload a valid .SVG vector file.');
      return;
    }

    const reader = new FileReader();
    reader.onload = (event) => {
      const content = event.target?.result as string;
      if (content && content.includes('<svg')) {
        setSvgContent(content);
        setActivePreset('custom');
        setCaption(`Figure: Custom Technical Schematic (${file.name})`);
      } else {
        alert('Invalid SVG file content.');
      }
    };
    reader.readAsText(file);
  };

  if (!question) return null;

  const presetList: {
    id: PresetType;
    category: 'ai' | 'algo' | 'ds' | 'hardware' | 'db_systems';
    name: string;
    sub: string;
    icon: any;
    color: string;
  }[] = [
    // Algorithms & Flow
    { id: 'flowchart', category: 'algo', name: 'Flowchart', sub: 'Control & Logic Flow', icon: GitBranch, color: 'text-indigo-600' },
    { id: 'state_machine', category: 'algo', name: 'State Machine', sub: 'DFA / NFA Automata', icon: Activity, color: 'text-sky-600' },
    // Data Structures & Graphs
    { id: 'tree', category: 'ds', name: 'Binary Tree (BST)', sub: 'Tree Hierarchy', icon: Binary, color: 'text-emerald-600' },
    { id: 'graph', category: 'ds', name: 'Network Graph', sub: 'Weighted Edges', icon: Network, color: 'text-teal-600' },
    // Digital Logic & Hardware
    { id: 'logic_gate', category: 'hardware', name: 'Logic Circuit', sub: 'Full Adder Schematic', icon: Cpu, color: 'text-blue-600' },
    // Database & Systems
    { id: 'er', category: 'db_systems', name: 'ER Diagram', sub: 'Entities & Relations', icon: Database, color: 'text-amber-600' },
    { id: 'system_arch', category: 'db_systems', name: '3-Tier Architecture', sub: 'Client / App / DB', icon: Server, color: 'text-purple-600' },
    // Math & Plots
    { id: 'curve', category: 'ds', name: 'Coordinate Plot', sub: 'Function & Loss Curve', icon: LineChart, color: 'text-pink-600' },
    // Neural Networks & DL
    { id: 'adam', category: 'ai', name: 'Adam Optimizer', sub: 'Momentum Updates', icon: Cpu, color: 'text-indigo-600' },
    { id: 'backprop', category: 'ai', name: 'Backprop Graph', sub: 'Forward & Error Flow', icon: Brain, color: 'text-emerald-600' },
    { id: 'perceptron', category: 'ai', name: 'Perceptron', sub: 'Weights & Threshold', icon: Sliders, color: 'text-blue-600' },
    { id: 'cnn', category: 'ai', name: 'CNN Feature Map', sub: 'Kernel & Stride', icon: Layers, color: 'text-rose-600' },
    { id: 'mlp', category: 'ai', name: 'MLP Layers', sub: 'Dense Topology', icon: Sparkles, color: 'text-amber-600' },
  ];

  const filteredPresets = activeCategory === 'all'
    ? presetList
    : presetList.filter((p) => p.category === activeCategory);

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`Question Diagram & Schematic: Q${question.question_number}`}
      maxWidth="max-w-5xl"
    >
      <div className="space-y-4">
        {/* Context Question Banner */}
        <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl">
          <div className="flex items-center justify-between gap-2 mb-1">
            <span className="text-xs font-bold text-slate-700 uppercase tracking-wider">
              Selected Question (Marks: {question.marks}M | {question.module_name || 'Module'})
            </span>
            {question.diagram_svg && (
              <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 flex items-center gap-1">
                <CheckCircle className="w-3 h-3" /> Diagram Attached
              </span>
            )}
          </div>
          <p className="text-xs text-slate-800 font-serif leading-relaxed line-clamp-2">
            {question.question_text}
          </p>
        </div>

        {errorMsg && (
          <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700 font-medium">
            {errorMsg}
          </div>
        )}

        <div className="flex items-center gap-1 p-1 bg-slate-100 rounded-xl w-fit text-xs font-bold">
          <button type="button" onClick={() => setMode('data')}
                  className={`px-3 py-1.5 rounded-lg ${mode === 'data' ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-600'}`}>
            Editable figure (data)
          </button>
          <button type="button" onClick={() => setMode('preset')}
                  className={`px-3 py-1.5 rounded-lg ${mode === 'preset' ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-600'}`}>
            Preset / custom SVG
          </button>
        </div>

        {mode === 'data' ? (
          <FigureDataEditor
            question={question}
            onSaved={(q) => { onDiagramUpdated(q); onClose(); }}
            onCancel={onClose}
          />
        ) : (<>
        {/* Multi-Domain Subject Categories */}
        <div>
          <div className="flex items-center justify-between mb-2">
            <label className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
              <span>Choose Diagram Domain &amp; Architecture:</span>
            </label>
            <div className="flex items-center gap-1 text-[11px]">
              <button
                type="button"
                onClick={() => setActiveCategory('all')}
                className={`px-2 py-0.5 rounded-md font-bold transition ${activeCategory === 'all' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}
              >
                All Domains
              </button>
              <button
                type="button"
                onClick={() => setActiveCategory('algo')}
                className={`px-2 py-0.5 rounded-md font-bold transition ${activeCategory === 'algo' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}
              >
                Algorithms
              </button>
              <button
                type="button"
                onClick={() => setActiveCategory('ds')}
                className={`px-2 py-0.5 rounded-md font-bold transition ${activeCategory === 'ds' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}
              >
                Data Structures &amp; Math
              </button>
              <button
                type="button"
                onClick={() => setActiveCategory('hardware')}
                className={`px-2 py-0.5 rounded-md font-bold transition ${activeCategory === 'hardware' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}
              >
                Digital Circuits
              </button>
              <button
                type="button"
                onClick={() => setActiveCategory('db_systems')}
                className={`px-2 py-0.5 rounded-md font-bold transition ${activeCategory === 'db_systems' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}
              >
                DBMS &amp; Architecture
              </button>
              <button
                type="button"
                onClick={() => setActiveCategory('ai')}
                className={`px-2 py-0.5 rounded-md font-bold transition ${activeCategory === 'ai' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}
              >
                Neural Networks
              </button>
            </div>
          </div>

          {/* Preset Buttons Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-2">
            {filteredPresets.map((item) => {
              const IconComp = item.icon;
              const isSelected = activePreset === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    setActivePreset(item.id);
                    generatePreset(item.id);
                  }}
                  className={`p-2 rounded-xl border text-left transition flex flex-col gap-0.5 items-start ${
                    isSelected
                      ? 'bg-indigo-50/80 border-indigo-500 text-indigo-900 ring-2 ring-indigo-200'
                      : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                  }`}
                >
                  <IconComp className={`w-4 h-4 ${item.color}`} />
                  <span className="text-xs font-bold leading-tight">{item.name}</span>
                  <span className="text-[9px] text-slate-500 leading-tight">{item.sub}</span>
                </button>
              );
            })}

            {/* Custom SVG Upload Button */}
            <button
              type="button"
              onClick={() => setActivePreset('custom')}
              className={`p-2 rounded-xl border text-left transition flex flex-col gap-0.5 items-start ${
                activePreset === 'custom'
                  ? 'bg-indigo-50/80 border-indigo-500 text-indigo-900 ring-2 ring-indigo-200'
                  : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
              }`}
            >
              <Code className="w-4 h-4 text-purple-600" />
              <span className="text-xs font-bold leading-tight">Custom SVG</span>
              <span className="text-[9px] text-slate-500 leading-tight">Code or Upload</span>
            </button>
          </div>
        </div>

        {/* Dynamic Parameter Tuning Controls */}
        {activePreset === 'flowchart' && (
          <div className="p-3 bg-slate-50/90 border border-slate-200 rounded-xl space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                <Sliders className="w-3.5 h-3.5 text-indigo-600" /> Flowchart Node Text &amp; Logic
              </span>
              <button
                type="button"
                onClick={() => generatePreset('flowchart')}
                className="text-xs font-bold text-indigo-600 hover:text-indigo-800 flex items-center gap-1"
              >
                <RefreshCw className="w-3 h-3" /> Refresh Flowchart
              </button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Decision Condition</label>
                <input
                  type="text"
                  value={flowchartParams.condition}
                  onChange={(e) => setFlowchartParams({ ...flowchartParams, condition: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">YES Action Process</label>
                <input
                  type="text"
                  value={flowchartParams.process_yes}
                  onChange={(e) => setFlowchartParams({ ...flowchartParams, process_yes: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">NO Output Return</label>
                <input
                  type="text"
                  value={flowchartParams.process_no}
                  onChange={(e) => setFlowchartParams({ ...flowchartParams, process_no: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg"
                />
              </div>
            </div>
          </div>
        )}

        {activePreset === 'tree' && (
          <div className="p-3 bg-slate-50/90 border border-slate-200 rounded-xl space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                <Sliders className="w-3.5 h-3.5 text-emerald-600" /> Binary Search Tree Node Values
              </span>
              <button
                type="button"
                onClick={() => generatePreset('tree')}
                className="text-xs font-bold text-emerald-600 hover:text-emerald-800 flex items-center gap-1"
              >
                <RefreshCw className="w-3 h-3" /> Refresh Tree
              </button>
            </div>
            <div className="grid grid-cols-4 sm:grid-cols-7 gap-2">
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Root Node</label>
                <input
                  type="text"
                  value={treeParams.root}
                  onChange={(e) => setTreeParams({ ...treeParams, root: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg text-center"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Left Child</label>
                <input
                  type="text"
                  value={treeParams.left}
                  onChange={(e) => setTreeParams({ ...treeParams, left: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg text-center"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Right Child</label>
                <input
                  type="text"
                  value={treeParams.right}
                  onChange={(e) => setTreeParams({ ...treeParams, right: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg text-center"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Left-Left</label>
                <input
                  type="text"
                  value={treeParams.ll}
                  onChange={(e) => setTreeParams({ ...treeParams, ll: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg text-center"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Left-Right</label>
                <input
                  type="text"
                  value={treeParams.lr}
                  onChange={(e) => setTreeParams({ ...treeParams, lr: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg text-center"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Right-Left</label>
                <input
                  type="text"
                  value={treeParams.rl}
                  onChange={(e) => setTreeParams({ ...treeParams, rl: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg text-center"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Right-Right</label>
                <input
                  type="text"
                  value={treeParams.rr}
                  onChange={(e) => setTreeParams({ ...treeParams, rr: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg text-center"
                />
              </div>
            </div>
          </div>
        )}

        {activePreset === 'adam' && (
          <div className="p-3 bg-slate-50/90 border border-slate-200 rounded-xl space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                <Sliders className="w-3.5 h-3.5 text-indigo-600" /> Adam Hyperparameters &amp; Gradient Values
              </span>
              <button
                type="button"
                onClick={() => generatePreset('adam')}
                className="text-xs font-bold text-indigo-600 hover:text-indigo-800 flex items-center gap-1"
              >
                <RefreshCw className="w-3 h-3" /> Refresh Graph
              </button>
            </div>
            <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Init Weight (w₀)</label>
                <input
                  type="text"
                  value={adamParams.w_init}
                  onChange={(e) => setAdamParams({ ...adamParams, w_init: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Learning Rate (η)</label>
                <input
                  type="text"
                  value={adamParams.lr}
                  onChange={(e) => setAdamParams({ ...adamParams, lr: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Beta 1 (β₁)</label>
                <input
                  type="text"
                  value={adamParams.beta1}
                  onChange={(e) => setAdamParams({ ...adamParams, beta1: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Beta 2 (β₂)</label>
                <input
                  type="text"
                  value={adamParams.beta2}
                  onChange={(e) => setAdamParams({ ...adamParams, beta2: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Gradient 1 (g₁)</label>
                <input
                  type="text"
                  value={adamParams.g1}
                  onChange={(e) => setAdamParams({ ...adamParams, g1: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold text-slate-500">Gradient 2 (g₂)</label>
                <input
                  type="text"
                  value={adamParams.g2}
                  onChange={(e) => setAdamParams({ ...adamParams, g2: e.target.value })}
                  className="w-full text-xs font-mono px-2 py-1 bg-white border border-slate-200 rounded-lg"
                />
              </div>
            </div>
          </div>
        )}

        {/* Live SVG Visual Preview */}
        <div>
          <label className="block text-xs font-bold text-slate-700 mb-1.5 flex items-center justify-between">
            <span>Visual Diagram Preview:</span>
            {activePreset === 'custom' && (
              <label className="cursor-pointer text-indigo-600 hover:text-indigo-800 text-[11px] font-bold flex items-center gap-1">
                <Upload className="w-3.5 h-3.5" /> Upload .SVG File
                <input type="file" accept=".svg" onChange={handleFileUpload} className="hidden" />
              </label>
            )}
          </label>
          <div className="p-3 bg-white border border-slate-200 rounded-2xl flex justify-center items-center overflow-x-auto min-h-[220px]">
            {svgContent ? (
              <div
                className="w-full max-w-[760px] flex justify-center"
                dangerouslySetInnerHTML={{ __html: svgContent }}
              />
            ) : (
              <div className="text-center text-slate-400 py-8">
                <Brain className="w-8 h-8 mx-auto mb-2 opacity-50" />
                <p className="text-xs">No diagram selected. Pick an architecture or domain above.</p>
              </div>
            )}
          </div>
        </div>

        {/* Caption Field */}
        <div>
          <label className="block text-xs font-bold text-slate-700 mb-1">
            Figure Caption (Printed below diagram in examination paper):
          </label>
          <input
            type="text"
            value={caption}
            onChange={(e) => setCaption(e.target.value)}
            placeholder="e.g. Figure 1: Computational Flow / Architecture Schematic"
            className="w-full text-xs font-medium px-3 py-2 bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-1 focus:ring-indigo-500"
          />
        </div>

        {/* Direct SVG Code Editor */}
        {activePreset === 'custom' && (
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Raw SVG Vector Code:
            </label>
            <textarea
              rows={4}
              value={svgContent}
              onChange={(e) => setSvgContent(e.target.value)}
              placeholder="<svg ...>...</svg>"
              className="w-full font-mono text-[11px] p-2.5 bg-slate-900 text-emerald-400 rounded-xl focus:outline-none"
            />
          </div>
        )}

        {/* Modal Action Buttons */}
        <div className="flex items-center justify-between pt-3 border-t border-slate-100">
          <div>
            {question.diagram_svg && (
              <button
                type="button"
                onClick={handleDeleteDiagram}
                disabled={isSaving}
                className="px-3.5 py-1.5 text-xs font-bold text-rose-600 hover:text-rose-700 hover:bg-rose-50 border border-rose-200 rounded-xl flex items-center gap-1.5 transition"
              >
                <Trash2 className="w-3.5 h-3.5" /> Remove Diagram
              </button>
            )}
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              disabled={isSaving}
              className="px-4 py-2 text-xs font-bold text-slate-600 hover:bg-slate-100 rounded-xl transition"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleSaveDiagram}
              disabled={isSaving || !svgContent}
              className="px-5 py-2 text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 rounded-xl shadow-xs transition flex items-center gap-1.5 disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5" />
              {isSaving ? 'Saving...' : 'Save Diagram to Question'}
            </button>
          </div>
        </div>
        </>)}
      </div>
    </Modal>
  );
};
