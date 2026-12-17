"""Uploaded notes are kept with their module, read topic by topic, and drive numericals and diagrams."""
import random

from app.services import material_store as S
from app.services.questions import materials as M
from app.services.questions import numericals_more as N
from app.services.questions import diagram_questions as D
from app.services.questions import bloom


def test_material_text_survives_a_course_plan_save():
    stored = "Module 2: Clustering\n\n--- Uploaded Document: notes.pdf ---\nk-means groups points around centroids."
    saved = S.with_materials("Module 2: Clustering (rebuilt from the course plan)", stored, ["notes.pdf"])
    base, blocks = S.split(saved)
    assert base.startswith("Module 2: Clustering (rebuilt")
    assert blocks == [("notes.pdf", "k-means groups points around centroids.")]


def test_formulas_are_cut_out_of_sentences_and_named():
    text = ("7.2 Min-Max normalization\nThe formula is x_scaled = (x-xmin)/(xmax-xmin). Suppose values are 2, 4 and 10.\n"
            "Accuracy = (TP + TN) / (TP + TN + FP + FN). It measures correctness.\n"
            "7 | 4 | (7-3)2+(4-7)2=25 | 4 | no |\nK = 3\n(3.0+3.4)/2=3.2 mm/s\nClusterCount := ClusterCount + 1\n")
    f = {x["formula"]: x["name"] for x in M.analyse(text).formulas}
    assert f == {"x_scaled = (x-xmin)/(xmax-xmin)": "Min-Max normalization",
                 "Accuracy = (TP + TN) / (TP + TN + FP + FN)": "Accuracy"}


def test_topic_facts_come_from_the_section_of_the_notes():
    notes = """Hierarchical Clustering
Hierarchical clustering is a method that builds a tree of nested clusters from the data points.
Steps of agglomerative clustering
1. Compute the proximity matrix
2. Let each data point be a cluster
3. Merge the two closest clusters
4. Update the proximity matrix
Types of hierarchical clustering
- Agglomerative
- Divisive
Limitations
- High time complexity for large data
- Sensitive to noise and outliers
Spectral Clustering
Spectral clustering uses eigenvalues of a similarity matrix."""
    f = M.topic_facts(notes, ["Hierarchical clustering algorithms"])
    assert f.definition.startswith("Hierarchical clustering is a method")
    assert f.steps == ["Compute the proximity matrix", "Let each data point be a cluster", "Merge the two closest clusters",
                       "Update the proximity matrix"]
    assert f.kinds == ["Agglomerative", "Divisive"]
    assert f.cons == ["High time complexity for large data", "Sensitive to noise and outliers"]


def test_new_numericals_are_verified_and_use_one_bloom_verb():
    for gen in (N.knn_classify, N.distance_measures, N.graph_traversal, N.feature_scaling, N.dbscan_1d):
        bands = next(g["bands"] for g in N.GENERATORS_MORE if g["fn"] is gen)
        for band in bands:
            for seed in range(5):
                q = gen(random.Random(seed), band)
                assert q is not None and q["verify"](q["data"]), (gen.__name__, band, seed)
                assert bloom.single_keyword(q["question_text"]), q["question_text"]
                assert bloom.classify(q["question_text"], band, "numerical", intended="L3")[0] == "L3"


def test_diagram_questions_come_in_two_forms():
    drawn = D.build_drawn("k-means clustering algorithm", 10, "L2", "diagram:kmeans")
    assert drawn["figure"] is None and drawn["question_text"].startswith("Explain the k-means clustering algorithm with a neat labelled diagram")
    tree = D.build_components("Types of hierarchical clustering", ["Agglomerative", "Divisive", "Hybrid"], 10, "L2", random.Random(3), noun="types")
    assert tree["question_text"].startswith("The figure shows the types of types of hierarchical clustering") is False
    assert "types of hierarchical clustering" in tree["question_text"]
