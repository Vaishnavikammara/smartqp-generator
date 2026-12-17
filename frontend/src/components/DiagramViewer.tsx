import React from 'react';
import { Question } from '../types';
import { Edit3, Plus, Image as ImageIcon } from 'lucide-react';

interface DiagramViewerProps {
  question: Question;
  onEditDiagram: (question: Question) => void;
  canEdit?: boolean;
}

export const DiagramViewer: React.FC<DiagramViewerProps> = ({
  question,
  onEditDiagram,
  canEdit = true,
}) => {
  const hasDiagram = Boolean(question.diagram_svg);

  if (!hasDiagram) {
    if (!canEdit) return null;
    return (
      <div className="mt-2.5 pt-2 border-t border-slate-100 flex items-center justify-between">
        <span className="text-[11px] text-slate-400 flex items-center gap-1">
          <ImageIcon className="w-3 h-3 text-slate-300" /> No diagram attached
        </span>
        <button
          type="button"
          onClick={() => onEditDiagram(question)}
          className="text-[11px] font-bold text-indigo-600 hover:text-indigo-800 flex items-center gap-1 bg-indigo-50/80 hover:bg-indigo-100 px-2.5 py-1 rounded-lg transition"
        >
          <Plus className="w-3 h-3" /> Add Neural Diagram
        </button>
      </div>
    );
  }

  return (
    <div className="mt-3 p-3 bg-white border border-slate-200/90 rounded-2xl shadow-2xs space-y-2">
      <div className="flex items-center justify-between border-b border-slate-100 pb-1.5">
        <span className="text-[11px] font-bold text-slate-700 flex items-center gap-1.5">
          <ImageIcon className="w-3.5 h-3.5 text-indigo-600" />
          {question.diagram_caption || 'Figure: Technical Diagram'}
        </span>
        {canEdit && (
          <button
            type="button"
            onClick={() => onEditDiagram(question)}
            className="text-[11px] font-bold text-indigo-600 hover:text-indigo-800 flex items-center gap-1 bg-indigo-50 hover:bg-indigo-100 px-2.5 py-1 rounded-lg transition"
          >
            <Edit3 className="w-3 h-3" /> Edit Diagram
          </button>
        )}
      </div>

      <div
        className="w-full flex justify-center items-center py-2 overflow-x-auto"
        dangerouslySetInnerHTML={{ __html: question.diagram_svg! }}
      />
    </div>
  );
};
