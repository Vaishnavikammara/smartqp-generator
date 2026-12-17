import os
import zipfile
from pathlib import Path
from typing import Optional, List, Dict, Any
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, Image
from reportlab.pdfgen import canvas
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

from app.config import EXPORT_DIR
from app.models import QuestionPaper, PaperSet, Question
from app.services.template_service import get_template



def _pair_groups(qs) -> set:
    """choice groups printed as EITHER Q(n) (a)+(b) OR Q(n+1) (a)+(b): groups holding two question numbers."""
    nums = {}
    for q in qs:
        cg = getattr(q, "choice_group", None)
        if getattr(q, "is_internal_choice", False) and cg is not None:
            nums.setdefault(cg, set()).add(q.question_number)
    return {cg for cg, ns in nums.items() if len(ns) > 1}


def _or_here(q, sub, prev_cg, prev_qno, pair_groups) -> bool:
    """OR row before this question? In a Q(n)/Q(n+1) pair only between the two questions (the parts of one
    question are answered together); in the older single-question format between (a) and (b)."""
    cg = getattr(q, "choice_group", None)
    if cg is None or cg != prev_cg:
        return False
    if cg in pair_groups:
        return q.question_number != prev_qno
    return (sub in ("b", "(b)", "b.") and q.question_number == prev_qno) or q.question_number != prev_qno

def _bl(q, default="L2"):
    """Bloom's level as an L1 to L6 code for exported papers."""
    from app.services.questions.bloom import to_code
    return getattr(q, "bloom_code", None) or to_code(getattr(q, "bloom_level", None)) or default


def _svg_to_rl_image(svg_str: str, max_width: float = 320, max_height: float = 160):
    """Converts raw SVG string to an in-memory ReportLab Image flowable using PyMuPDF."""
    if not svg_str or not svg_str.strip():
        return None
    try:
        import pymupdf
        import io
        from reportlab.platypus import Image as RLImage
        doc = pymupdf.open(stream=svg_str.encode('utf-8'), filetype='svg')
        if not doc.page_count:
            return None
        page = doc[0]
        pix = page.get_pixmap(dpi=150)
        png_bytes = pix.tobytes("png")
        
        orig_w = pix.width
        orig_h = pix.height
        if orig_w <= 0 or orig_h <= 0:
            return None
        aspect = orig_h / orig_w
        target_w = min(max_width, orig_w * 0.72)
        target_h = target_w * aspect
        if target_h > max_height:
            target_h = max_height
            target_w = target_h / aspect
        return RLImage(io.BytesIO(png_bytes), width=target_w, height=target_h)
    except Exception as e:
        logger.warning(f"Error converting SVG to ReportLab image: {e}")
        return None


def _build_question_flowables(q: Question, q_style, max_img_w: float = 320, max_img_h: float = 160):
    """Builds a list of flowables for a question cell, including text and diagram if available."""
    flowables = [Paragraph(q.question_text, q_style)]
    svg_data = getattr(q, "diagram_svg", None)
    if svg_data and svg_data.strip():
        rl_img = _svg_to_rl_image(svg_data, max_width=max_img_w, max_height=max_img_h)
        if rl_img:
            from reportlab.platypus import Spacer
            from reportlab.lib.styles import ParagraphStyle
            flowables.append(Spacer(1, 4))
            flowables.append(rl_img)
            caption = getattr(q, "diagram_caption", None)
            if caption:
                cap_style = ParagraphStyle(
                    f'CapStyle_{q.id}',
                    parent=q_style,
                    fontSize=7.5,
                    leading=9.5,
                    textColor=colors.HexColor("#475569"),
                    alignment=1
                )
                flowables.append(Paragraph(f"<i>{caption}</i>", cap_style))
    return flowables


def _add_diagram_to_docx_cell(cell, svg_str: str, caption: str = None, width_inches: float = 3.6):
    """Adds converted SVG diagram image to a python-docx table cell."""
    if not svg_str or not svg_str.strip():
        return
    try:
        import pymupdf
        import io
        from docx.shared import Inches, Pt, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        doc = pymupdf.open(stream=svg_str.encode('utf-8'), filetype='svg')
        if not doc.page_count:
            return
        pix = doc[0].get_pixmap(dpi=180)
        png_bytes = pix.tobytes("png")
        
        p = cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run()
        run.add_picture(io.BytesIO(png_bytes), width=Inches(width_inches))
        
        if caption:
            p_cap = cell.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.paragraph_format.space_before = Pt(0)
            p_cap.paragraph_format.space_after = Pt(2)
            run_cap = p_cap.add_run(caption)
            run_cap.font.italic = True
            run_cap.font.size = Pt(8)
            run_cap.font.color.rgb = RGBColor(100, 116, 139)
    except Exception as e:
        logger.warning(f"Error embedding diagram in docx cell: {e}")



class NumberedCanvas(canvas.Canvas):
    """Adds 'Page X of Y' numbering to ReportLab PDFs."""
    def __init__(self, *args, **kwargs):
        super(NumberedCanvas, self).__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_number(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 9)
        self.setFillColor(colors.HexColor("#4b5563"))
        text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(A4[0] - 40, 24, text)
        self.drawString(40, 24, "SmartQP – Confidential Examination Paper")
        self.setStrokeColor(colors.HexColor("#d1d5db"))
        self.setLineWidth(0.5)
        self.line(40, 36, A4[0] - 40, 36)
        self.restoreState()


def _get_sec(q: Question) -> str:
    s = getattr(q, "section_name", None)
    if s:
        s_low = s.strip().lower()
        if "part a" in s_low or "section a" in s_low:
            return "Part A"
        if "part b" in s_low or "section b" in s_low:
            return "Part B"
        if "part c" in s_low or "section c" in s_low:
            return "Part C"
    if q.marks <= 2:
        return "Part A"
    if q.marks <= 5:
        return "Part B"
    return "Part C"


def _calc_co_distribution(questions: List[Question]) -> Dict[str, int]:
    """Dynamically aggregates marks across Course Outcomes CO1 to CO5."""
    co_totals = {"CO1": 0, "CO2": 0, "CO3": 0, "CO4": 0, "CO5": 0}
    for q in questions:
        tag = (q.co_level or "").strip().upper().replace(" ", "")
        matched = False
        for co in ["CO1", "CO2", "CO3", "CO4", "CO5"]:
            if co in tag:
                co_totals[co] += q.marks
                matched = True
                break
        if not matched:
            co_totals["CO1"] += q.marks
    return co_totals


def _build_presidency_pdf(paper: QuestionPaper, paper_set: PaperSet, file_path: str, tpl: Dict[str, Any]) -> str:
    """Builds a pixel-perfect PDF strictly according to the Presidency University Examination format."""
    doc = SimpleDocTemplate(
        file_path,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=26,
        bottomMargin=42
    )

    styles = getSampleStyleSheet()

    h_inst = ParagraphStyle(
        'PUInst',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=16,
        alignment=1,
        textColor=colors.HexColor("#0f172a")
    )
    h_city = ParagraphStyle(
        'PUCity',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=13,
        alignment=1,
        textColor=colors.HexColor("#334155")
    )
    t_center = ParagraphStyle(
        'TCenter',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        alignment=1,
        textColor=colors.HexColor("#0f172a")
    )
    t_center_norm = ParagraphStyle(
        'TCenterNorm',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        alignment=1,
        textColor=colors.HexColor("#1e293b")
    )
    t_left = ParagraphStyle(
        'TLeft',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#0f172a")
    )
    t_left_bold = ParagraphStyle(
        'TLeftBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#0f172a")
    )
    q_body = ParagraphStyle(
        'QBody',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#0f172a")
    )

    story = []

    # 1. Roll No Grid (1 row, 13 cells)
    roll_cells = [Paragraph("<b>Roll No.</b>", t_center)] + [Paragraph("", t_center_norm) for _ in range(12)]
    roll_table = Table([roll_cells], colWidths=[67] + [38]*12)
    roll_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#334155")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#64748b")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
    ]))
    story.append(roll_table)
    story.append(Spacer(1, 6))

    # 2. Centered Logo & Header
    logo_path = Path(__file__).resolve().parent.parent / "static" / "presidency_logo.png"
    if logo_path.exists():
        logo_img = Image(str(logo_path), width=44, height=41)
        logo_table = Table([[logo_img]], colWidths=[523])
        logo_table.setStyle(TableStyle([
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 2),
        ]))
        story.append(logo_table)

    story.append(Paragraph("PRESIDENCY UNIVERSITY", h_inst))
    story.append(Paragraph("Bengaluru", h_city))
    story.append(Spacer(1, 5))

    # 3. Table 1 (Exam Name & Schedule)
    exam_name = getattr(paper, "examination_name", None) or "End - Term Examinations – December 2025"
    exam_date_str = getattr(paper, "exam_date", None) or "00 / 00/ 0000"
    exam_time_str = getattr(paper, "exam_time", None) or "00:00am – 00:00pm"
    exam_sched_str = f"Date: {exam_date_str}                                                                                    Time: {exam_time_str}"
    
    t1_data = [
        [Paragraph(f"<b>{exam_name}</b>", t_center)],
        [Paragraph(exam_sched_str, t_left_bold)]
    ]
    t1 = Table(t1_data, colWidths=[523])
    t1.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#334155")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#64748b")),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t1)
    story.append(Spacer(1, 3))

    # 4. Table 2 (Academic Metadata)
    subj = paper.subject
    school_name = getattr(paper, "school_name", None) or (subj.school_name if subj else None) or "School of Computer Science and Engineering"
    prog_name = getattr(paper, "program_name", None) or (subj.program_name if subj else None) or (subj.course_name if subj else None) or "M.Tech CSE Specialization in Data Science"
    course_code = subj.subject_code if subj and subj.subject_code else "DSC4002"
    course_name = subj.subject_name if subj and subj.subject_name else "Data Analytics and Visualization"
    sem_val = subj.semester if subj and subj.semester else "1"
    weight_val = getattr(paper, "weightage", None) or (subj.weightage if subj else None) or "50%"

    t2_data = [
        [Paragraph(f"<b>School:</b> {school_name}", t_left), Paragraph(f"<b>Program:</b> {prog_name}", t_left), ""],
        [Paragraph(f"<b>Course Code:</b> {course_code}", t_left), Paragraph(f"<b>Course Name:</b> {course_name}", t_left), ""],
        [Paragraph(f"<b>Semester:</b> {sem_val}", t_left), Paragraph(f"<b>Max Marks:</b> {paper_set.total_marks}", t_left), Paragraph(f"<b>Weightage:</b> {weight_val}", t_left)],
    ]
    t2 = Table(t2_data, colWidths=[185, 230, 108])
    t2.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#334155")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#64748b")),
        ('SPAN', (1, 0), (2, 0)),
        ('SPAN', (1, 1), (2, 1)),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(t2)
    story.append(Spacer(1, 3))

    # 5. Table 3 (CO - Levels Dynamic Marks Distribution)
    co_dist = _calc_co_distribution(paper_set.questions)
    t3_data = [
        [
            Paragraph("<b>CO - Levels</b>", t_center),
            Paragraph("<b>CO1</b>", t_center),
            Paragraph("<b>CO2</b>", t_center),
            Paragraph("<b>CO3</b>", t_center),
            Paragraph("<b>CO4</b>", t_center),
            Paragraph("<b>CO5</b>", t_center)
        ],
        [
            Paragraph("<b>Marks</b>", t_center),
            Paragraph(str(co_dist["CO1"]) if co_dist["CO1"] else "", t_center_norm),
            Paragraph(str(co_dist["CO2"]) if co_dist["CO2"] else "", t_center_norm),
            Paragraph(str(co_dist["CO3"]) if co_dist["CO3"] else "", t_center_norm),
            Paragraph(str(co_dist["CO4"]) if co_dist["CO4"] else "", t_center_norm),
            Paragraph(str(co_dist["CO5"]) if co_dist["CO5"] else "", t_center_norm)
        ]
    ]
    t3 = Table(t3_data, colWidths=[98, 85, 85, 85, 85, 85])
    t3.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#334155")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#64748b")),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
    ]))
    story.append(t3)
    story.append(Spacer(1, 5))

    # 6. Instructions
    inst_heading = ParagraphStyle('InstHead', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9, leading=12)
    inst_body = ParagraphStyle('InstBody', parent=styles['Normal'], fontName='Helvetica', fontSize=8.5, leading=11.5)
    story.append(Paragraph("Instructions:", inst_heading))
    story.append(Paragraph("Read all questions carefully and answer accordingly.", inst_body))
    story.append(Paragraph("Do not write anything on the question paper other than roll number.", inst_body))
    story.append(Spacer(1, 5))

    # 7. Partition questions into Part A, Part B and Part C
    all_qs = sorted(paper_set.questions, key=lambda q: (q.question_number, q.sub_question_label or "", q.id))
    def _get_sec(q):
        s = getattr(q, "section_name", None)
        if s:
            s_low = s.strip().lower()
            if "part a" in s_low or "section a" in s_low: return "Part A"
            if "part b" in s_low or "section b" in s_low: return "Part B"
            if "part c" in s_low or "section c" in s_low: return "Part C"
        if q.marks <= 2: return "Part A"
        if q.marks <= 5: return "Part B"
        return "Part C"

    part_a_qs = [q for q in all_qs if _get_sec(q) == "Part A"]
    part_b_qs = [q for q in all_qs if _get_sec(q) == "Part B"]
    part_c_qs = [q for q in all_qs if _get_sec(q) == "Part C"]

    # Part A Table
    story.append(Paragraph("<b>Part A</b>", t_center))
    story.append(Spacer(1, 2))

    total_pa_m = sum(q.marks for q in part_a_qs)
    part_a_header_str = f"Answer ALL the Questions. Each question carries 2marks.                                                {len(part_a_qs)}Q x 2M={total_pa_m}M"
    part_a_data = [
        [Paragraph(f"<b>{part_a_header_str}</b>", t_left_bold), "", "", "", ""],
        [
            Paragraph("<b>Q.No</b>", t_center),
            Paragraph("<b>Questions</b>", t_left_bold),
            Paragraph("<b>Marks</b>", t_center),
            Paragraph("<b>Bloom's Level</b>", t_center),
            Paragraph("<b>CO</b>", t_center)
        ]
    ]

    for q in part_a_qs:
        part_a_data.append([
            Paragraph(f"{q.question_number}.", t_center),
            _build_question_flowables(q, q_body, max_img_w=340),
            Paragraph(f"{q.marks} Marks", t_center_norm),
            Paragraph(_bl(q, "L1"), t_center_norm),
            Paragraph(q.co_level or "CO1", t_center_norm)
        ])

    table_a = Table(part_a_data, colWidths=[35, 348, 50, 50, 40])
    table_a.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#334155")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#64748b")),
        ('SPAN', (0, 0), (4, 0)),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 4),
        ('RIGHTPADDING', (0,0), (-1,-1), 4),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('ALIGN', (0,1), (0,-1), 'CENTER'),
        ('ALIGN', (2,1), (-1,-1), 'CENTER'),
    ]))
    story.append(table_a)
    story.append(Spacer(1, 8))

    # Part B Table
    if part_b_qs:
        total_b_marks = sum(q.marks for q in part_b_qs)
        has_internal_choice = any(getattr(q, "is_internal_choice", False) for q in part_b_qs)
        has_subparts = has_internal_choice or any("b." in (q.question_text or "").lower() or "\nb." in (q.question_text or "") for q in part_b_qs)

        # Calculate actual answerable marks for Part B
        from app.services.choice import answerable_marks as _ans
        ans_b_marks = _ans(part_b_qs)

        story.append(Paragraph("<b>Part B</b>", t_center))
        header_b_label = f"Answer the Questions.                                                                      Total Marks: {ans_b_marks}" if has_internal_choice else f"Answer the Questions.                                                                      Total Marks: {total_b_marks}"
        story.append(Paragraph(header_b_label, t_left_bold))
        story.append(Spacer(1, 2))

        if has_subparts:
            # 6-column format with subparts (a), (b) and OR
            part_b_data = [
                [
                    Paragraph("<b>Q.No</b>", t_center),
                    Paragraph("<b>Sub</b>", t_center),
                    Paragraph("<b>Questions</b>", t_left_bold),
                    Paragraph("<b>Marks</b>", t_center),
                    Paragraph("<b>Bloom's Level</b>", t_center),
                    Paragraph("<b>CO</b>", t_center)
                ]
            ]
            col_widths_b = [32, 28, 323, 50, 50, 40]
            prev_cg = None
            prev_qno = None
            pair_groups = _pair_groups(part_b_qs)
            for idx, q in enumerate(part_b_qs):
                cg = getattr(q, "choice_group", None)
                sub_label = getattr(q, "sub_question_label", None) or ("b" if (idx % 2 == 1) else "a")
                formatted_sub = f"({sub_label})" if not sub_label.startswith("(") else sub_label

                if getattr(q, "is_internal_choice", False) and cg is not None:
                    # If this is alternative b of the same pair, add OR row before it
                    if _or_here(q, sub_label, prev_cg, prev_qno, pair_groups):
                        part_b_data.append([Paragraph("<b>Or</b>", t_center), "", "", "", "", ""])
                    q_num_label = f"{q.question_number}." if (cg != prev_cg or q.question_number != prev_qno) else ""
                    prev_cg = cg
                    prev_qno = q.question_number
                else:
                    q_num_label = f"{q.question_number}."
                    if idx % 4 == 1 and idx + 1 < len(part_b_qs):
                        part_b_data.append([Paragraph("<b>Or</b>", t_center), "", "", "", "", ""])

                part_b_data.append([
                    Paragraph(q_num_label, t_center),
                    Paragraph(formatted_sub, t_center),
                    _build_question_flowables(q, q_body, max_img_w=320),
                    Paragraph(f"{q.marks} Marks", t_center_norm),
                    Paragraph(_bl(q, "L2"), t_center_norm),
                    Paragraph(q.co_level or "CO2", t_center_norm)
                ])

            table_b_styles = [
                ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#334155")),
                ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#64748b")),
                ('TOPPADDING', (0,0), (-1,-1), 3),
                ('BOTTOMPADDING', (0,0), (-1,-1), 3),
                ('LEFTPADDING', (0,0), (-1,-1), 4),
                ('RIGHTPADDING', (0,0), (-1,-1), 4),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('ALIGN', (0,0), (1,-1), 'CENTER'),
                ('ALIGN', (3,0), (-1,-1), 'CENTER'),
            ]
            for row_i, row in enumerate(part_b_data):
                if row[0].text == "<b>Or</b>":
                    table_b_styles.append(('SPAN', (0, row_i), (5, row_i)))
                    table_b_styles.append(('ALIGN', (0, row_i), (5, row_i), 'CENTER'))
                    table_b_styles.append(('BACKGROUND', (0, row_i), (5, row_i), colors.HexColor("#f8fafc")))
        else:
            part_b_data = [
                [
                    Paragraph("<b>Q.No</b>", t_center),
                    Paragraph("<b>Questions</b>", t_left_bold),
                    Paragraph("<b>Marks</b>", t_center),
                    Paragraph("<b>Bloom's Level</b>", t_center),
                    Paragraph("<b>CO</b>", t_center)
                ]
            ]
            col_widths_b = [35, 348, 50, 50, 40]
            for q in part_b_qs:
                part_b_data.append([
                    Paragraph(f"{q.question_number}.", t_center),
                    _build_question_flowables(q, q_body, max_img_w=340),
                    Paragraph(f"{q.marks} Marks", t_center_norm),
                    Paragraph(_bl(q, "L2"), t_center_norm),
                    Paragraph(q.co_level or "CO2", t_center_norm)
                ])

            table_b_styles = [
                ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#334155")),
                ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#64748b")),
                ('TOPPADDING', (0,0), (-1,-1), 3),
                ('BOTTOMPADDING', (0,0), (-1,-1), 3),
                ('LEFTPADDING', (0,0), (-1,-1), 4),
                ('RIGHTPADDING', (0,0), (-1,-1), 4),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('ALIGN', (0,0), (0,-1), 'CENTER'),
                ('ALIGN', (2,0), (-1,-1), 'CENTER'),
            ]

        table_b = Table(part_b_data, colWidths=col_widths_b)
        table_b.setStyle(TableStyle(table_b_styles))
        story.append(table_b)

    # Part C Table
    if part_c_qs:
        story.append(Spacer(1, 8))
        total_c_marks = sum(q.marks for q in part_c_qs)
        has_internal_choice_c = any(getattr(q, "is_internal_choice", False) for q in part_c_qs)
        has_subparts_c = has_internal_choice_c or any("b." in (q.question_text or "").lower() or "\nb." in (q.question_text or "") for q in part_c_qs)

        from app.services.choice import answerable_marks as _ans

        ans_c_marks = _ans(part_c_qs)

        story.append(Paragraph("<b>Part C</b>", t_center))
        header_c_label = f"Answer the Questions.                                                                      Total Marks: {ans_c_marks}" if has_internal_choice_c else f"Answer the Questions.                                                                      Total Marks: {total_c_marks}"
        story.append(Paragraph(header_c_label, t_left_bold))
        story.append(Spacer(1, 2))

        if has_subparts_c:
            part_c_data = [
                [
                    Paragraph("<b>Q.No</b>", t_center),
                    Paragraph("<b>Sub</b>", t_center),
                    Paragraph("<b>Questions</b>", t_left_bold),
                    Paragraph("<b>Marks</b>", t_center),
                    Paragraph("<b>Bloom's Level</b>", t_center),
                    Paragraph("<b>CO</b>", t_center)
                ]
            ]
            col_widths_c = [32, 28, 323, 50, 50, 40]
            prev_cg = None
            prev_qno = None
            pair_groups = _pair_groups(part_c_qs)
            for idx, q in enumerate(part_c_qs):
                cg = getattr(q, "choice_group", None)
                sub_label = getattr(q, "sub_question_label", None) or ("b" if (idx % 2 == 1) else "a")
                formatted_sub = f"({sub_label})" if not sub_label.startswith("(") else sub_label

                if getattr(q, "is_internal_choice", False) and cg is not None:
                    if _or_here(q, sub_label, prev_cg, prev_qno, pair_groups):
                        part_c_data.append([Paragraph("<b>Or</b>", t_center), "", "", "", "", ""])
                    q_num_label = f"{q.question_number}." if (cg != prev_cg or q.question_number != prev_qno) else ""
                    prev_cg = cg
                    prev_qno = q.question_number
                else:
                    q_num_label = f"{q.question_number}."
                    if idx % 4 == 1 and idx + 1 < len(part_c_qs):
                        part_c_data.append([Paragraph("<b>Or</b>", t_center), "", "", "", "", ""])

                part_c_data.append([
                    Paragraph(q_num_label, t_center),
                    Paragraph(formatted_sub, t_center),
                    _build_question_flowables(q, q_body, max_img_w=320),
                    Paragraph(f"{q.marks} Marks", t_center_norm),
                    Paragraph(_bl(q, "L3"), t_center_norm),
                    Paragraph(q.co_level or "CO3", t_center_norm)
                ])

            table_c_styles = [
                ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#334155")),
                ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#64748b")),
                ('TOPPADDING', (0,0), (-1,-1), 3),
                ('BOTTOMPADDING', (0,0), (-1,-1), 3),
                ('LEFTPADDING', (0,0), (-1,-1), 4),
                ('RIGHTPADDING', (0,0), (-1,-1), 4),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('ALIGN', (0,0), (1,-1), 'CENTER'),
                ('ALIGN', (3,0), (-1,-1), 'CENTER'),
            ]
            for row_i, row in enumerate(part_c_data):
                if row[0].text == "<b>Or</b>":
                    table_c_styles.append(('SPAN', (0, row_i), (5, row_i)))
                    table_c_styles.append(('ALIGN', (0, row_i), (5, row_i), 'CENTER'))
                    table_c_styles.append(('BACKGROUND', (0, row_i), (5, row_i), colors.HexColor("#f8fafc")))
        else:
            part_c_data = [
                [
                    Paragraph("<b>Q.No</b>", t_center),
                    Paragraph("<b>Questions</b>", t_left_bold),
                    Paragraph("<b>Marks</b>", t_center),
                    Paragraph("<b>Bloom's Level</b>", t_center),
                    Paragraph("<b>CO</b>", t_center)
                ]
            ]
            col_widths_c = [35, 348, 50, 50, 40]
            for q in part_c_qs:
                part_c_data.append([
                    Paragraph(f"{q.question_number}.", t_center),
                    _build_question_flowables(q, q_body, max_img_w=340),
                    Paragraph(f"{q.marks} Marks", t_center_norm),
                    Paragraph(_bl(q, "L3"), t_center_norm),
                    Paragraph(q.co_level or "CO3", t_center_norm)
                ])

            table_c_styles = [
                ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#334155")),
                ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#64748b")),
                ('TOPPADDING', (0,0), (-1,-1), 3),
                ('BOTTOMPADDING', (0,0), (-1,-1), 3),
                ('LEFTPADDING', (0,0), (-1,-1), 4),
                ('RIGHTPADDING', (0,0), (-1,-1), 4),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('ALIGN', (0,0), (0,-1), 'CENTER'),
                ('ALIGN', (2,0), (-1,-1), 'CENTER'),
            ]

        table_c = Table(part_c_data, colWidths=col_widths_c)
        table_c.setStyle(TableStyle(table_c_styles))
        story.append(table_c)

    story.append(Spacer(1, 14))
    story.append(Paragraph("--- END OF QUESTION PAPER ---", ParagraphStyle('EndMsg', parent=styles['Normal'], alignment=1, fontSize=8.5, textColor=colors.HexColor("#64748b"))))

    doc.build(story, canvasmaker=NumberedCanvas)
    return file_path


def _build_presidency_docx(paper: QuestionPaper, paper_set: PaperSet, file_path: str, tpl: Dict[str, Any]) -> str:
    """Builds a pixel-perfect Word (.docx) file strictly according to the Presidency University Examination format."""
    doc = docx.Document()

    for section in doc.sections:
        section.top_margin = Inches(0.5)
        section.bottom_margin = Inches(0.5)
        section.left_margin = Inches(0.5)
        section.right_margin = Inches(0.5)

    # 1. Roll No Table (1 row, 13 cells)
    roll_table = doc.add_table(rows=1, cols=13)
    roll_table.style = 'Table Grid'
    roll_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    roll_table.cell(0, 0).text = "Roll No."
    if roll_table.cell(0, 0).paragraphs[0].runs:
        roll_table.cell(0, 0).paragraphs[0].runs[0].bold = True
    for c_i in range(1, 13):
        roll_table.cell(0, c_i).text = " "

    # 2. Centered Logo & Header
    logo_path = Path(__file__).resolve().parent.parent / "static" / "presidency_logo.png"
    if logo_path.exists():
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_before = Pt(4)
        p_logo.paragraph_format.space_after = Pt(2)
        p_logo.add_run().add_picture(str(logo_path), width=Inches(0.85))

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(1)
    run_title = p_title.add_run("PRESIDENCY UNIVERSITY")
    run_title.bold = True
    run_title.font.size = Pt(14)
    run_title.font.name = "Calibri"

    p_city = doc.add_paragraph()
    p_city.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_city.paragraph_format.space_after = Pt(6)
    run_city = p_city.add_run("Bengaluru")
    run_city.font.size = Pt(10.5)
    run_city.font.name = "Calibri"

    # 3. Table 1 (Exam Name & Schedule)
    exam_name = getattr(paper, "examination_name", None) or "End - Term Examinations – December 2025"
    exam_date_str = getattr(paper, "exam_date", None) or "00 / 00/ 0000"
    exam_time_str = getattr(paper, "exam_time", None) or "00:00am – 00:00pm"
    exam_sched_str = f"Date: {exam_date_str}                                                                                                    Time: {exam_time_str}"
    
    t1 = doc.add_table(rows=2, cols=1)
    t1.style = 'Table Grid'
    t1.alignment = WD_TABLE_ALIGNMENT.CENTER
    t1.cell(0, 0).text = exam_name
    t1.cell(0, 0).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if t1.cell(0, 0).paragraphs[0].runs:
        t1.cell(0, 0).paragraphs[0].runs[0].bold = True
    t1.cell(1, 0).text = exam_sched_str

    doc.add_paragraph().paragraph_format.space_after = Pt(2)

    # 4. Table 2 (Academic Details)
    subj = paper.subject
    school_name = getattr(paper, "school_name", None) or (subj.school_name if subj else None) or "School of Computer Science and Engineering"
    prog_name = getattr(paper, "program_name", None) or (subj.program_name if subj else None) or (subj.course_name if subj else None) or "M.Tech CSE Specialization in Data Science"
    course_code = subj.subject_code if subj and subj.subject_code else "DSC4002"
    course_name = subj.subject_name if subj and subj.subject_name else "Data Analytics and Visualization"
    sem_val = subj.semester if subj and subj.semester else "1"
    weight_val = getattr(paper, "weightage", None) or (subj.weightage if subj else None) or "50%"

    t2 = doc.add_table(rows=3, cols=3)
    t2.style = 'Table Grid'
    t2.alignment = WD_TABLE_ALIGNMENT.CENTER

    t2.cell(0, 0).text = f"School: {school_name}"
    t2.cell(0, 1).text = f"Program: {prog_name}"
    t2.cell(0, 1).merge(t2.cell(0, 2))

    t2.cell(1, 0).text = f"Course Code: {course_code}"
    t2.cell(1, 1).text = f"Course Name: {course_name}"
    t2.cell(1, 1).merge(t2.cell(1, 2))

    t2.cell(2, 0).text = f"Semester: {sem_val}"
    t2.cell(2, 1).text = f"Max Marks: {paper_set.total_marks}"
    t2.cell(2, 2).text = f"Weightage: {weight_val}"

    for row in t2.rows:
        for cell in row.cells:
            if cell.paragraphs and cell.paragraphs[0].runs:
                cell.paragraphs[0].runs[0].font.size = Pt(9.5)

    doc.add_paragraph().paragraph_format.space_after = Pt(2)

    # 5. Table 3 (CO - Levels Distribution)
    co_dist = _calc_co_distribution(paper_set.questions)
    t3 = doc.add_table(rows=2, cols=6)
    t3.style = 'Table Grid'
    t3.alignment = WD_TABLE_ALIGNMENT.CENTER
    co_hdrs = ["CO - Levels", "CO1", "CO2", "CO3", "CO4", "CO5"]
    co_vals = [
        "Marks",
        str(co_dist["CO1"]) if co_dist["CO1"] else "",
        str(co_dist["CO2"]) if co_dist["CO2"] else "",
        str(co_dist["CO3"]) if co_dist["CO3"] else "",
        str(co_dist["CO4"]) if co_dist["CO4"] else "",
        str(co_dist["CO5"]) if co_dist["CO5"] else ""
    ]

    for col_idx in range(6):
        t3.cell(0, col_idx).text = co_hdrs[col_idx]
        t3.cell(0, col_idx).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        if t3.cell(0, col_idx).paragraphs[0].runs:
            t3.cell(0, col_idx).paragraphs[0].runs[0].bold = True

        t3.cell(1, col_idx).text = co_vals[col_idx]
        t3.cell(1, col_idx).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        if col_idx == 0 and t3.cell(1, 0).paragraphs[0].runs:
            t3.cell(1, 0).paragraphs[0].runs[0].bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # 6. Instructions
    p_inst = doc.add_paragraph()
    p_inst.paragraph_format.space_after = Pt(1)
    r_inst_h = p_inst.add_run("Instructions:\n")
    r_inst_h.bold = True
    r_inst_h.font.size = Pt(9.5)
    r_inst_b1 = p_inst.add_run("Read all questions carefully and answer accordingly.\n")
    r_inst_b1.font.size = Pt(9)
    r_inst_b2 = p_inst.add_run("Do not write anything on the question paper other than roll number.")
    r_inst_b2.font.size = Pt(9)

    # 7. Questions Partitioning
    all_qs = sorted(paper_set.questions, key=lambda q: (q.question_number, q.sub_question_label or "", q.id))
    part_a_qs = [q for q in all_qs if _get_sec(q) == "Part A"]
    part_b_qs = [q for q in all_qs if _get_sec(q) == "Part B"]
    part_c_qs = [q for q in all_qs if _get_sec(q) == "Part C"]

    # Part A Table
    p_pa = doc.add_paragraph()
    p_pa.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_pa.paragraph_format.space_before = Pt(4)
    p_pa.paragraph_format.space_after = Pt(2)
    r_pa = p_pa.add_run("Part A")
    r_pa.bold = True
    r_pa.font.size = Pt(11)

    t_pa = doc.add_table(rows=2 + len(part_a_qs), cols=5)
    t_pa.style = 'Table Grid'
    t_pa.alignment = WD_TABLE_ALIGNMENT.CENTER

    total_pa_m = sum(q.marks for q in part_a_qs)
    pa_instr = f"Answer ALL the Questions. Each question carries 2marks.                                                {len(part_a_qs)}Q x 2M={total_pa_m}M"
    t_pa.cell(0, 0).text = pa_instr
    for col_i in range(1, 5):
        t_pa.cell(0, 0).merge(t_pa.cell(0, col_i))
    if t_pa.cell(0, 0).paragraphs[0].runs:
        t_pa.cell(0, 0).paragraphs[0].runs[0].bold = True

    headers_a = ["Q.No", "Questions", "Marks", "Bloom's Level", "CO"]
    for col_i, h in enumerate(headers_a):
        t_pa.cell(1, col_i).text = h
        t_pa.cell(1, col_i).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        if t_pa.cell(1, col_i).paragraphs[0].runs:
            t_pa.cell(1, col_i).paragraphs[0].runs[0].bold = True

    for r_i, q in enumerate(part_a_qs):
        row_cells = t_pa.rows[2 + r_i].cells
        row_cells[0].text = f"{q.question_number}."
        row_cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        row_cells[1].text = q.question_text
        _add_diagram_to_docx_cell(row_cells[1], getattr(q, 'diagram_svg', None), getattr(q, 'diagram_caption', None))
        row_cells[2].text = f"{q.marks} Marks"
        row_cells[2].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        row_cells[3].text = _bl(q, "L1")
        row_cells[3].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        row_cells[4].text = q.co_level or "CO1"
        row_cells[4].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Part B Table
    if part_b_qs:
        total_b_marks = sum(q.marks for q in part_b_qs)
        p_pb = doc.add_paragraph()
        p_pb.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_pb.paragraph_format.space_before = Pt(8)
        p_pb.paragraph_format.space_after = Pt(2)
        r_pb = p_pb.add_run("Part B")
        r_pb.bold = True
        r_pb.font.size = Pt(11)

        has_internal_choice = any(getattr(q, "is_internal_choice", False) for q in part_b_qs)
        has_subparts = has_internal_choice or any("b." in (q.question_text or "").lower() or "\nb." in (q.question_text or "") for q in part_b_qs)

        # Calculate actual answerable marks for Part B
        from app.services.choice import answerable_marks as _ans
        ans_b_marks = _ans(part_b_qs)

        p_pb_sub = doc.add_paragraph()
        p_pb_sub.paragraph_format.space_after = Pt(2)
        header_b_label = f"                                                                          Answer the Questions.                                 Total Marks: {ans_b_marks}" if has_internal_choice else f"                                                                          Answer the Questions.                                 Total Marks: {total_b_marks}"
        r_pb_sub = p_pb_sub.add_run(header_b_label)
        r_pb_sub.bold = True
        r_pb_sub.font.size = Pt(9.5)

        if has_subparts:
            t_pb = doc.add_table(rows=1, cols=6)
            t_pb.style = 'Table Grid'
            t_pb.alignment = WD_TABLE_ALIGNMENT.CENTER

            headers_b = ["Q.No", "Sub", "Questions", "Marks", "Bloom's Level", "CO"]
            for col_i, h in enumerate(headers_b):
                t_pb.cell(0, col_i).text = h
                t_pb.cell(0, col_i).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                if t_pb.cell(0, col_i).paragraphs[0].runs:
                    t_pb.cell(0, col_i).paragraphs[0].runs[0].bold = True

            prev_cg = None
            prev_qno = None
            pair_groups = _pair_groups(part_b_qs)
            for idx, q in enumerate(part_b_qs):
                cg = getattr(q, "choice_group", None)
                sub_label = getattr(q, "sub_question_label", None) or ("b" if (idx % 2 == 1) else "a")
                formatted_sub = f"({sub_label})" if not sub_label.startswith("(") else sub_label

                if getattr(q, "is_internal_choice", False) and cg is not None:
                    if _or_here(q, sub_label, prev_cg, prev_qno, pair_groups):
                        or_cells = t_pb.add_row().cells
                        or_cells[0].text = "Or"
                        or_cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                        if or_cells[0].paragraphs[0].runs:
                            or_cells[0].paragraphs[0].runs[0].bold = True
                        for c_i in range(1, 6):
                            or_cells[0].merge(or_cells[c_i])
                    q_num_label = f"{q.question_number}." if (cg != prev_cg or q.question_number != prev_qno) else ""
                    prev_cg = cg
                    prev_qno = q.question_number
                else:
                    q_num_label = f"{q.question_number}."
                    if idx % 4 == 1 and idx + 1 < len(part_b_qs):
                        or_cells = t_pb.add_row().cells
                        or_cells[0].text = "Or"
                        or_cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                        if or_cells[0].paragraphs[0].runs:
                            or_cells[0].paragraphs[0].runs[0].bold = True
                        for c_i in range(1, 6):
                            or_cells[0].merge(or_cells[c_i])

                row_cells = t_pb.add_row().cells
                row_cells[0].text = q_num_label
                row_cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[1].text = formatted_sub
                row_cells[1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[2].text = q.question_text
                _add_diagram_to_docx_cell(row_cells[2], getattr(q, 'diagram_svg', None), getattr(q, 'diagram_caption', None))
                row_cells[3].text = f"{q.marks} Marks"
                row_cells[3].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[4].text = _bl(q, "L2")
                row_cells[4].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[5].text = q.co_level or "CO2"
                row_cells[5].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        else:
            t_pb = doc.add_table(rows=1 + len(part_b_qs), cols=5)
            t_pb.style = 'Table Grid'
            t_pb.alignment = WD_TABLE_ALIGNMENT.CENTER

            headers_b = ["Q.No", "Questions", "Marks", "Bloom's Level", "CO"]
            for col_i, h in enumerate(headers_b):
                t_pb.cell(0, col_i).text = h
                t_pb.cell(0, col_i).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                if t_pb.cell(0, col_i).paragraphs[0].runs:
                    t_pb.cell(0, col_i).paragraphs[0].runs[0].bold = True

            for r_i, q in enumerate(part_b_qs):
                row_cells = t_pb.rows[1 + r_i].cells
                row_cells[0].text = f"{q.question_number}."
                row_cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[1].text = q.question_text
                _add_diagram_to_docx_cell(row_cells[1], getattr(q, 'diagram_svg', None), getattr(q, 'diagram_caption', None))
                row_cells[2].text = f"{q.marks} Marks"
                row_cells[2].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[3].text = _bl(q, "L2")
                row_cells[3].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[4].text = q.co_level or "CO2"
                row_cells[4].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Part C Table
    if part_c_qs:
        total_c_marks = sum(q.marks for q in part_c_qs)
        p_pc = doc.add_paragraph()
        p_pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_pc.paragraph_format.space_before = Pt(8)
        p_pc.paragraph_format.space_after = Pt(2)
        r_pc = p_pc.add_run("Part C")
        r_pc.bold = True
        r_pc.font.size = Pt(11)

        has_internal_choice_c = any(getattr(q, "is_internal_choice", False) for q in part_c_qs)
        has_subparts_c = has_internal_choice_c or any("b." in (q.question_text or "").lower() or "\nb." in (q.question_text or "") for q in part_c_qs)

        from app.services.choice import answerable_marks as _ans

        ans_c_marks = _ans(part_c_qs)

        p_pc_sub = doc.add_paragraph()
        p_pc_sub.paragraph_format.space_after = Pt(2)
        header_c_label = f"                                                                          Answer the Questions.                                 Total Marks: {ans_c_marks}" if has_internal_choice_c else f"                                                                          Answer the Questions.                                 Total Marks: {total_c_marks}"
        r_pc_sub = p_pc_sub.add_run(header_c_label)
        r_pc_sub.bold = True
        r_pc_sub.font.size = Pt(9.5)

        if has_subparts_c:
            t_pc = doc.add_table(rows=1, cols=6)
            t_pc.style = 'Table Grid'
            t_pc.alignment = WD_TABLE_ALIGNMENT.CENTER

            headers_c = ["Q.No", "Sub", "Questions", "Marks", "Bloom's Level", "CO"]
            for col_i, h in enumerate(headers_c):
                t_pc.cell(0, col_i).text = h
                t_pc.cell(0, col_i).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                if t_pc.cell(0, col_i).paragraphs[0].runs:
                    t_pc.cell(0, col_i).paragraphs[0].runs[0].bold = True

            prev_cg = None
            prev_qno = None
            pair_groups = _pair_groups(part_c_qs)
            for idx, q in enumerate(part_c_qs):
                cg = getattr(q, "choice_group", None)
                sub_label = getattr(q, "sub_question_label", None) or ("b" if (idx % 2 == 1) else "a")
                formatted_sub = f"({sub_label})" if not sub_label.startswith("(") else sub_label

                if getattr(q, "is_internal_choice", False) and cg is not None:
                    if _or_here(q, sub_label, prev_cg, prev_qno, pair_groups):
                        or_cells = t_pc.add_row().cells
                        or_cells[0].text = "Or"
                        or_cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                        if or_cells[0].paragraphs[0].runs:
                            or_cells[0].paragraphs[0].runs[0].bold = True
                        for c_i in range(1, 6):
                            or_cells[0].merge(or_cells[c_i])
                    q_num_label = f"{q.question_number}." if (cg != prev_cg or q.question_number != prev_qno) else ""
                    prev_cg = cg
                    prev_qno = q.question_number
                else:
                    q_num_label = f"{q.question_number}."
                    if idx % 4 == 1 and idx + 1 < len(part_c_qs):
                        or_cells = t_pc.add_row().cells
                        or_cells[0].text = "Or"
                        or_cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                        if or_cells[0].paragraphs[0].runs:
                            or_cells[0].paragraphs[0].runs[0].bold = True
                        for c_i in range(1, 6):
                            or_cells[0].merge(or_cells[c_i])

                row_cells = t_pc.add_row().cells
                row_cells[0].text = q_num_label
                row_cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[1].text = formatted_sub
                row_cells[1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[2].text = q.question_text
                _add_diagram_to_docx_cell(row_cells[2], getattr(q, 'diagram_svg', None), getattr(q, 'diagram_caption', None))
                row_cells[3].text = f"{q.marks} Marks"
                row_cells[3].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[4].text = _bl(q, "L3")
                row_cells[4].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[5].text = q.co_level or "CO3"
                row_cells[5].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        else:
            t_pc = doc.add_table(rows=1 + len(part_c_qs), cols=5)
            t_pc.style = 'Table Grid'
            t_pc.alignment = WD_TABLE_ALIGNMENT.CENTER

            headers_c = ["Q.No", "Questions", "Marks", "Bloom's Level", "CO"]
            for col_i, h in enumerate(headers_c):
                t_pc.cell(0, col_i).text = h
                t_pc.cell(0, col_i).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                if t_pc.cell(0, col_i).paragraphs[0].runs:
                    t_pc.cell(0, col_i).paragraphs[0].runs[0].bold = True

            for r_i, q in enumerate(part_c_qs):
                row_cells = t_pc.rows[1 + r_i].cells
                row_cells[0].text = f"{q.question_number}."
                row_cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[1].text = q.question_text
                _add_diagram_to_docx_cell(row_cells[1], getattr(q, 'diagram_svg', None), getattr(q, 'diagram_caption', None))
                row_cells[2].text = f"{q.marks} Marks"
                row_cells[2].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[3].text = _bl(q, "L3")
                row_cells[3].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                row_cells[4].text = q.co_level or "CO3"
                row_cells[4].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph().paragraph_format.space_before = Pt(12)
    p_end = doc.add_paragraph("--- END OF QUESTION PAPER ---")
    p_end.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if p_end.runs:
        p_end.runs[0].font.size = Pt(8.5)
        p_end.runs[0].font.color.rgb = RGBColor(100, 116, 139)

    doc.save(file_path)
    return file_path


def export_set_to_pdf(
    paper: QuestionPaper,
    paper_set: PaperSet,
    include_tags: bool = False,
    template_id: str = "presidency_univ",
    custom_template: Optional[Dict[str, Any]] = None
) -> str:
    """Generates a polished academic PDF examination paper based on the selected Institute Template."""
    tpl = get_template(template_id, custom_template)
    filename = f"Paper_{paper.id}_{paper_set.set_label.replace(' ', '_')}_{template_id}.pdf"
    file_path = str(EXPORT_DIR / filename)

    if template_id == "presidency_univ":
        return _build_presidency_pdf(paper, paper_set, file_path, tpl)

    doc = SimpleDocTemplate(
        file_path,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=50
    )

    styles = getSampleStyleSheet()
    
    inst_style = ParagraphStyle(
        'InstHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        alignment=1,
        textColor=colors.HexColor("#0f172a")
    )
    
    sub_header_style = ParagraphStyle(
        'SubHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=14,
        alignment=1,
        textColor=colors.HexColor("#334155")
    )

    exam_title_style = ParagraphStyle(
        'ExamTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=15,
        alignment=1,
        textColor=colors.HexColor("#1e293b")
    )

    set_badge_style = ParagraphStyle(
        'SetBadge',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=13,
        alignment=1,
        textColor=colors.HexColor("#4338ca")
    )

    meta_style = ParagraphStyle(
        'MetaStyle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#1e293b")
    )

    meta_bold = ParagraphStyle(
        'MetaBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#1e293b")
    )

    instruc_style = ParagraphStyle(
        'Instruction',
        parent=styles['Normal'],
        fontName='Helvetica-Oblique',
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#475569")
    )

    q_text_style = ParagraphStyle(
        'QText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#0f172a")
    )

    col_center_style = ParagraphStyle(
        'ColCenter',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        alignment=1,
        textColor=colors.HexColor("#0f172a")
    )

    story = []

    # 1. USN / Register Number Grid
    if tpl.get("show_usn_box", True):
        usn_boxes = [Paragraph(f"<b>{tpl.get('usn_label', 'USN / Reg. No.')}</b>", meta_bold)]
        count = tpl.get("usn_box_count", 10)
        for _ in range(count):
            usn_boxes.append(Paragraph("", meta_style))
        usn_table = Table([usn_boxes], colWidths=[95] + [16]*count)
        usn_table.setStyle(TableStyle([
            ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#475569")),
            ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#94a3b8")),
            ('BACKGROUND', (0,0), (0,0), colors.HexColor("#f1f5f9")),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0), (-1,-1), 3),
            ('BOTTOMPADDING', (0,0), (-1,-1), 3),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ]))
        story.append(usn_table)
        story.append(Spacer(1, 6))

    # 2. Header Information
    inst_name = tpl.get("header_title") or (paper.subject.institute_name if paper.subject else "INSTITUTION OF HIGHER EDUCATION")
    dept_name = paper.subject.department_name if paper.subject else "DEPARTMENT OF COMPUTER SCIENCE & ENGINEERING"
    exam_name = paper.examination_name or tpl.get("header_subtitle") or "SEMESTER END EXAMINATION"

    story.append(Paragraph(inst_name.upper(), inst_style))
    story.append(Spacer(1, 2))
    story.append(Paragraph(dept_name.upper(), sub_header_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph(exam_name.upper(), exam_title_style))
    story.append(Spacer(1, 5))

    # Set Badge
    set_box_data = [[Paragraph(f"• {paper_set.set_label.upper()} •", set_badge_style)]]
    set_box_table = Table(set_box_data, colWidths=[120])
    set_box_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#eef2ff")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#6366f1")),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
    ]))
    story.append(set_box_table)
    story.append(Spacer(1, 6))

    # 3. Meta Table
    subj = paper.subject
    subj_code_str = f" [{subj.subject_code}]" if subj and subj.subject_code else ""
    l_val = paper.lecture_hours or (subj.lecture_hours if subj else 3)
    t_val = paper.tutorial_hours or (subj.tutorial_hours if subj else 0)
    p_val = paper.practical_hours or (subj.practical_hours if subj else 0)
    c_val = paper.credits or (subj.credits if subj else 3)
    ltpc_str = f"L: {l_val}  T: {t_val}  P: {p_val}  C: {c_val}"
    weight_str = paper.weightage or (subj.weightage if subj else "100%")
    prog_str = paper.program_name or (subj.program_name if subj else (subj.course_name if subj else "B.Tech"))

    meta_table_data = [
        [
            Paragraph(f"<b>Program / Degree:</b> {prog_str}", meta_style),
            Paragraph(f"<b>Examination:</b> {paper.examination_name or 'Semester Exam'}", meta_style),
        ],
        [
            Paragraph(f"<b>Course / Subject:</b> {subj.subject_name if subj else 'Course'}{subj_code_str}", meta_bold),
            Paragraph(f"<b>Structure (L-T-P-C):</b> {ltpc_str}", meta_style),
        ],
        [
            Paragraph(f"<b>Semester & Year:</b> {subj.semester or 'Semester V'} | AY {subj.academic_year or '2025-26'}", meta_style),
            Paragraph(f"<b>Weightage:</b> {weight_str}", meta_style),
        ],
        [
            Paragraph(f"<b>Time Duration:</b> {paper.duration_minutes or 180} Minutes", meta_style),
            Paragraph(f"<b>Max. Marks:</b> {paper_set.total_marks}", meta_bold),
        ]
    ]

    meta_table = Table(meta_table_data, colWidths=[315, 205])
    meta_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#94a3b8")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#e2e8f0")),
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f8fafc")),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 6))

    # 4. Instructions
    instructions_text = tpl.get("instructions") or paper.instructions or "1. Answer all questions. 2. Figures to the right indicate full marks."
    story.append(Paragraph(f"<b>Instructions:</b> {instructions_text.replace(chr(10), '<br/>')}", instruc_style))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#334155"), spaceAfter=8))

    # 5. Questions Table
    show_obe = tpl.get("show_obe_columns", False) or include_tags
    if show_obe:
        q_table_data = [
            [
                Paragraph("<b>Q.No</b>", col_center_style),
                Paragraph("<b>Question Description</b>", meta_bold),
                Paragraph("<b>Marks</b>", col_center_style),
                Paragraph("<b>CO</b>", col_center_style),
                Paragraph("<b>BTL</b>", col_center_style),
            ]
        ]
        col_widths = [35, 365, 42, 38, 40]
    else:
        q_table_data = [
            [
                Paragraph("<b>Q.No</b>", col_center_style),
                Paragraph("<b>Question Description</b>", meta_bold),
                Paragraph("<b>Marks</b>", ParagraphStyle('HRight', parent=meta_bold, alignment=2))
            ]
        ]
        col_widths = [40, 430, 50]

    questions = sorted(paper_set.questions, key=lambda q: (q.question_number, q.id))
    table_styles_custom = [
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#f1f5f9")),
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#0f172a")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#cbd5e1")),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 4),
        ('RIGHTPADDING', (0,0), (-1,-1), 4),
    ]

    prev_cg = None
    prev_qno = None
    pair_groups = _pair_groups(questions)
    for q in questions:
        q_content = _build_question_flowables(q, q_text_style, max_img_w=340)
        cg = getattr(q, "choice_group", None)
        sub = getattr(q, "sub_question_label", None)
        is_choice = getattr(q, "is_internal_choice", False)

        if is_choice and cg is not None:
            if _or_here(q, sub, prev_cg, prev_qno, pair_groups):
                or_row = [Paragraph("<b>OR</b>", col_center_style)] + ["" for _ in range(len(col_widths) - 1)]
                q_table_data.append(or_row)
                row_idx = len(q_table_data) - 1
                table_styles_custom.append(('SPAN', (0, row_idx), (-1, row_idx)))
                table_styles_custom.append(('ALIGN', (0, row_idx), (-1, row_idx), 'CENTER'))
                table_styles_custom.append(('BACKGROUND', (0, row_idx), (-1, row_idx), colors.HexColor("#f8fafc")))

            sub_str = f"({sub})" if sub and not sub.startswith("(") else (f"({sub})" if sub else "")
            q_num_label = f"<b>Q{q.question_number}. {sub_str}</b>" if (cg != prev_cg or q.question_number != prev_qno) else f"<b>{sub_str}</b>"
            prev_cg = cg
            prev_qno = q.question_number
        else:
            q_num_label = f"<b>Q{q.question_number}.</b>"
            prev_cg = None
            prev_qno = None

        if show_obe:
            q_table_data.append([
                Paragraph(q_num_label, col_center_style),
                q_content,
                Paragraph(f"[{q.marks}]", col_center_style),
                Paragraph(f"{q.co_level or 'CO1'}", col_center_style),
                Paragraph(_bl(q, 'L2'), col_center_style),
            ])
        else:
            q_table_data.append([
                Paragraph(q_num_label, meta_style),
                q_content,
                Paragraph(f"[{q.marks}]", ParagraphStyle('MRight', parent=meta_bold, alignment=2))
            ])

    q_table = Table(q_table_data, colWidths=col_widths)
    q_table.setStyle(TableStyle(table_styles_custom))
    story.append(q_table)

    # 6. Sign-off Blocks
    sign_blocks = tpl.get("sign_off_blocks", [])
    if sign_blocks:
        story.append(Spacer(1, 24))
        sign_cols = [Paragraph(f"___________________<br/><b>{block}</b>", ParagraphStyle('Sign', parent=meta_style, alignment=1)) for block in sign_blocks]
        sign_table = Table([sign_cols], colWidths=[520 // len(sign_blocks)] * len(sign_blocks))
        sign_table.setStyle(TableStyle([
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(sign_table)

    story.append(Spacer(1, 16))
    story.append(Paragraph("--- END OF QUESTION PAPER ---", ParagraphStyle('EndMsg', parent=styles['Normal'], alignment=1, fontSize=8.5, textColor=colors.HexColor("#64748b"))))

    doc.build(story, canvasmaker=NumberedCanvas)
    return file_path


def export_set_to_docx(
    paper: QuestionPaper,
    paper_set: PaperSet,
    include_tags: bool = False,
    template_id: str = "presidency_univ",
    custom_template: Optional[Dict[str, Any]] = None
) -> str:
    """Generates a clean formatted Word (.docx) document strictly following the chosen Institute Template."""
    tpl = get_template(template_id, custom_template)
    filename = f"Paper_{paper.id}_{paper_set.set_label.replace(' ', '_')}_{template_id}.docx"
    file_path = str(EXPORT_DIR / filename)

    if template_id == "presidency_univ":
        return _build_presidency_docx(paper, paper_set, file_path, tpl)

    doc = docx.Document()

    # 1. USN / Register Number Grid
    if tpl.get("show_usn_box", True):
        count = tpl.get("usn_box_count", 10)
        usn_table = doc.add_table(rows=1, cols=count + 1)
        usn_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        usn_table.cell(0, 0).text = f"{tpl.get('usn_label', 'USN / Reg No:')}"
        if usn_table.cell(0, 0).paragraphs[0].runs:
            usn_table.cell(0, 0).paragraphs[0].runs[0].bold = True
        for col_i in range(1, count + 1):
            usn_table.cell(0, col_i).text = " "
        doc.add_paragraph()

    # 2. Document Header
    inst_name = tpl.get("header_title") or (paper.subject.institute_name if paper.subject else "INSTITUTION OF HIGHER EDUCATION")
    inst_p = doc.add_paragraph()
    inst_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    inst_run = inst_p.add_run(inst_name.upper())
    inst_run.bold = True
    inst_run.font.size = Pt(13)

    dept_p = doc.add_paragraph()
    dept_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    dept_run = dept_p.add_run(paper.subject.department_name.upper() if paper.subject else "DEPARTMENT")
    dept_run.bold = True
    dept_run.font.size = Pt(10.5)

    exam_title = paper.examination_name or tpl.get("header_subtitle") or "SEMESTER EXAMINATION"
    exam_p = doc.add_paragraph()
    exam_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    exam_run = exam_p.add_run(f"{exam_title.upper()} - [{paper_set.set_label.upper()}]")
    exam_run.bold = True
    exam_run.font.size = Pt(11)
    exam_run.font.color.rgb = RGBColor(67, 56, 202)

    # 3. Details table
    table = doc.add_table(rows=3, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True

    table.cell(0, 0).text = f"Course: {paper.subject.course_name if paper.subject else ''}"
    table.cell(0, 1).text = f"Duration: {paper.duration_minutes or 180} Minutes"
    table.cell(1, 0).text = f"Subject: {paper.subject.subject_name if paper.subject else ''} ({paper.subject.subject_code or ''})"
    table.cell(1, 1).text = f"Maximum Marks: {paper_set.total_marks}"
    table.cell(2, 0).text = f"Semester/Year: {paper.subject.semester or ''} {paper.subject.academic_year or ''}"
    table.cell(2, 1).text = f"Total Questions: {len(paper_set.questions)}"

    doc.add_paragraph()
    
    # 4. Instructions
    instruc_p = doc.add_paragraph()
    instructions_text = tpl.get("instructions") or paper.instructions or "Answer all questions. Figures to the right indicate full marks."
    instruc_p.add_run(f"Instructions: {instructions_text}").italic = True

    doc.add_paragraph()

    # 5. Questions Table
    show_obe = tpl.get("show_obe_columns", False) or include_tags
    num_cols = 5 if show_obe else 3

    q_table = doc.add_table(rows=1, cols=num_cols)
    q_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr_cells = q_table.rows[0].cells
    
    hdr_cells[0].text = "Q.No"
    hdr_cells[1].text = "Question Description"
    hdr_cells[2].text = "Marks"
    if show_obe:
        hdr_cells[3].text = "CO"
        hdr_cells[4].text = "Bloom's"

    for cell in hdr_cells:
        if cell.paragraphs and cell.paragraphs[0].runs:
            cell.paragraphs[0].runs[0].bold = True

    questions = sorted(paper_set.questions, key=lambda q: (q.question_number, q.id))
    prev_cg = None
    prev_qno = None
    pair_groups = _pair_groups(questions)
    for q in questions:
        cg = getattr(q, "choice_group", None)
        sub = getattr(q, "sub_question_label", None)
        is_choice = getattr(q, "is_internal_choice", False)

        if is_choice and cg is not None:
            if _or_here(q, sub, prev_cg, prev_qno, pair_groups):
                or_row = q_table.add_row().cells
                or_row[0].text = "OR"
                or_row[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                if or_row[0].paragraphs[0].runs:
                    or_row[0].paragraphs[0].runs[0].bold = True
                for c_i in range(1, num_cols):
                    or_row[0].merge(or_row[c_i])

            sub_str = f"({sub})" if sub and not sub.startswith("(") else (f"({sub})" if sub else "")
            q_num_text = f"Q{q.question_number}. {sub_str}" if (cg != prev_cg or q.question_number != prev_qno) else f"{sub_str}"
            prev_cg = cg
            prev_qno = q.question_number
        else:
            q_num_text = f"Q{q.question_number}."
            prev_cg = None
            prev_qno = None

        row_cells = q_table.add_row().cells
        row_cells[0].text = q_num_text
        row_cells[1].text = q.question_text
        _add_diagram_to_docx_cell(row_cells[1], getattr(q, 'diagram_svg', None), getattr(q, 'diagram_caption', None))
        row_cells[2].text = f"[{q.marks}]"
        if show_obe:
            row_cells[3].text = str(q.co_level or "CO1")
            row_cells[4].text = _bl(q, "L2")

    # 6. Sign-off Blocks
    sign_blocks = tpl.get("sign_off_blocks", [])
    if sign_blocks:
        doc.add_paragraph()
        doc.add_paragraph()
        sign_table = doc.add_table(rows=1, cols=len(sign_blocks))
        sign_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        for idx, block in enumerate(sign_blocks):
            cell = sign_table.cell(0, idx)
            cell.text = f"____________________\n{block}"
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph()
    end_p = doc.add_paragraph("--- END OF QUESTION PAPER ---")
    end_p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.save(file_path)
    return file_path


def export_all_sets_bundle(
    paper: QuestionPaper,
    fmt: str = "pdf",
    include_tags: bool = False,
    template_id: str = "presidency_univ",
    custom_template: Optional[Dict[str, Any]] = None
) -> str:
    """Exports all sets as a single ZIP archive formatted according to the selected Institute Template."""
    zip_filename = f"Paper_{paper.id}_All_Sets_{template_id}_{fmt.upper()}.zip"
    zip_path = str(EXPORT_DIR / zip_filename)

    generated_files = []
    for s in paper.sets:
        if fmt.lower() == "pdf":
            fpath = export_set_to_pdf(paper, s, include_tags=include_tags, template_id=template_id, custom_template=custom_template)
        else:
            fpath = export_set_to_docx(paper, s, include_tags=include_tags, template_id=template_id, custom_template=custom_template)
        generated_files.append(fpath)

    with zipfile.ZipFile(zip_path, 'w') as zipf:
        for f in generated_files:
            zipf.write(f, arcname=os.path.basename(f))

    return zip_path
