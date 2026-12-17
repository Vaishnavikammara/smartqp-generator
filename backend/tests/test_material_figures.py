"""Figures and passages from uploaded course material, the Gemini prompt that carries them, and the
EITHER Q(n) (a)+(b) OR Q(n+1) (a)+(b) layout of exported papers."""
import io
import json
from types import SimpleNamespace

from app.services.questions import material_images as MI
from app.services.questions import materials as M
from app.services.questions.engine import SyllabusTopic, build_prompt
from app.services import exporter as E


def test_figure_captions_are_headings_not_sentence_fragments():
    good = ["Label Spreading Algorithm", "Random Walk with restart", "MLP : Multi Layer Perceptron", "Text augmentation"]
    bad = ["data", "Consider the insertion of points: (5, 25), (15, 55)", "Based on all the possible random walks starting from",
           "HOPFIELD NUMERICAL", "Prof. Avrim Blum", "Results: webpages", "delayed outcome quality. A model is not",
           "Slide 12", "lots of unlabeled data to train a predictive model"]
    assert [MI._clean_caption(x) for x in good] == good
    assert [MI._clean_caption(x) for x in bad] == [""] * len(bad)


def test_diagram_pictures_are_kept_and_photos_dropped():
    from PIL import Image, ImageDraw
    diagram = Image.new("RGB", (400, 240), "white")
    d = ImageDraw.Draw(diagram)
    d.rectangle([20, 20, 140, 80], outline="black"); d.line([140, 50, 260, 50], fill="black"); d.rectangle([260, 20, 380, 80], outline="black")
    photo = Image.effect_noise((400, 240), 90).convert("RGB")
    def jpeg(img):
        b = io.BytesIO(); img.save(b, format="PNG"); return b.getvalue()
    assert MI._prepare(jpeg(diagram)) is not None
    assert MI._prepare(jpeg(photo)) is None
    assert MI._prepare(jpeg(Image.new("RGB", (60, 40), "white"))) is None      # an icon


def test_figure_svg_embeds_the_image_for_review_pdf_and_docx():
    img = MI.MaterialImage(caption="Label Spreading Algorithm", width=300, height=120, b64="AAAA", key="k1")
    svg = img.svg()
    assert svg.startswith("<svg") and 'href="data:image/jpeg;base64,AAAA"' in svg and 'viewBox="0 0 300 120"' in svg


def test_broken_formulas_from_pdf_text_are_skipped():
    f = [x["formula"] for x in M.analyse("Running mean: mu_new = alpha * mu_old + * mu_batch\n"
                                         "Accuracy = (TP + TN) / (TP + TN + FP + FN)\n").formulas]
    assert f == ["Accuracy = (TP + TN) / (TP + TN + FP + FN)"]


def test_gemini_prompt_carries_the_course_material():
    topic = SyllabusTopic(1, 2, "Clustering", "k-means clustering", ["centroids", "elbow method"], 0)
    material = {"excerpts_from_faculty_notes": ["k-means assigns each point to the nearest centroid ..."],
                "steps": ["Choose k", "Assign points", "Update centroids"], "figures_in_notes": ["K-Means Algorithm"]}
    _, user = build_prompt("ML", "Clustering", topic, 10, "descriptive", "Medium", "L3", "CO2", [], [], material=material)
    data = json.loads(user)
    assert data["course_material"]["steps"] == ["Choose k", "Assign points", "Update centroids"]
    assert any("course_material" in r for r in data["rules"])
    _, plain = build_prompt("ML", "Clustering", topic, 10, "descriptive", "Medium", "L3", "CO2", [], [])
    assert json.loads(plain)["course_material"] is None


def _q(no, sub, cg):
    return SimpleNamespace(question_number=no, sub_question_label=sub, choice_group=cg, is_internal_choice=True)


def test_export_puts_or_only_between_q11_and_q12():
    qs = [_q(11, "a", 11), _q(11, "b", 11), _q(12, "a", 11), _q(12, "b", 11)]
    pairs = E._pair_groups(qs)
    ors, prev_cg, prev_no = [], None, None
    for q in qs:
        ors.append(E._or_here(q, q.sub_question_label, prev_cg, prev_no, pairs))
        prev_cg, prev_no = q.choice_group, q.question_number
    assert ors == [False, False, True, False]          # 11(a) 11(b) OR 12(a) 12(b)
    old = [_q(13, "a", 13), _q(13, "b", 13)]           # older format: Q13 (a) OR (b)
    assert E._or_here(old[1], "b", 13, 13, E._pair_groups(old)) is True
