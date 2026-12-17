"""
Diagram-based questions.

A diagram-based question GIVES the student a figure and asks about it. The figure is a
standard structure from the syllabus area (a processing pipeline, an architecture, a
state diagram) drawn from structured data, with two blocks blanked and labelled P and Q.
The question is worded with command verbs from the faculty's Bloom reference table for
its level:
  L1 Remember   identify / name / label the blanked blocks
  L2 Understand identify + explain / describe
  L3 Apply      demonstrate / use the figure to trace an example + identify
  L4 Analyse    identify + analyse / examine dependencies and effects of a fault
Answer points always include the hidden block names, so the answer is checkable.
"""
from __future__ import annotations

import random
import re
from typing import Any, Dict, List, Optional, Tuple

# (id, topic regex, title, figure type, steps OR (nodes, edges), example input used in L3 wording)
TEMPLATES: List[Dict[str, Any]] = [
    {"id": "dip_steps", "keys": r"fundamental steps|digital image processing|image processing system|components of (an )?image",
     "title": "Fundamental steps in digital image processing", "type": "flow",
     "steps": ["Image acquisition", "Image enhancement", "Image restoration", "Morphological processing", "Segmentation",
               "Representation & description", "Object recognition"], "example": "a scanned vehicle number plate"},
    {"id": "compression", "keys": r"compression|coding redundancy|huffman|encoder",
     "title": "Image compression system model", "type": "flow",
     "steps": ["Input image", "Mapper", "Quantizer", "Symbol encoder", "Channel", "Symbol decoder", "Inverse mapper", "Output image"],
     "example": "a 512 x 512 greyscale medical image"},
    {"id": "restoration", "keys": r"restoration|degradation",
     "title": "Image degradation and restoration model", "type": "flow",
     "steps": ["Input image f(x,y)", "Degradation function H", "Additive noise", "Degraded image g(x,y)", "Restoration filter", "Estimate of f(x,y)"],
     "example": "a motion-blurred photograph"},
    {"id": "segmentation", "keys": r"segmentation|region growing|thresholding|edge detection",
     "title": "Edge-based segmentation pipeline", "type": "flow",
     "steps": ["Input image", "Smoothing", "Gradient computation", "Non-maximum suppression", "Edge linking", "Segmented regions"],
     "example": "an X-ray image of a hand"},
    {"id": "cnn", "keys": r"convolutional|\bcnn|pooling|feature map",
     "title": "Convolutional neural network for image classification", "type": "flow",
     "steps": ["Input image", "Convolution + ReLU", "Pooling", "Convolution + ReLU", "Pooling", "Flatten", "Fully connected", "Softmax"],
     "example": "a 32 x 32 colour image of a traffic sign"},
    {"id": "lstm", "keys": r"\blstm|long short|gated recurrent|\bgru",
     "title": "Information flow in an LSTM cell", "type": "flow",
     "steps": ["Input x_t and h_(t-1)", "Forget gate", "Input gate", "Candidate cell state", "Cell state update", "Output gate", "Hidden state h_t"],
     "example": "the third word of a sentence"},
    {"id": "rnn", "keys": r"recurrent|\brnn|sequence model|time series",
     "title": "Recurrent network unrolled in time", "type": "flow",
     "steps": ["x1", "Hidden state h1", "x2", "Hidden state h2", "x3", "Hidden state h3", "Output y3"],
     "example": "a three-day temperature sequence"},
    {"id": "autoencoder", "keys": r"autoencoder",
     "title": "Autoencoder", "type": "flow",
     "steps": ["Input x", "Encoder", "Latent code z", "Decoder", "Reconstruction x'", "Reconstruction loss"],
     "example": "a noisy handwritten digit"},
    {"id": "gan", "keys": r"generative adversarial|\bgans?\b",
     "title": "Generative adversarial network", "type": "graph",
     "nodes": ["Noise z", "Generator", "Fake sample", "Real data", "Discriminator", "Real / Fake"],
     "edges": [("Noise z", "Generator"), ("Generator", "Fake sample"), ("Fake sample", "Discriminator"),
               ("Real data", "Discriminator"), ("Discriminator", "Real / Fake")], "example": "a batch of face images"},
    {"id": "transformer", "keys": r"attention|transformer|self-attention",
     "title": "Transformer encoder block", "type": "flow",
     "steps": ["Input embedding", "Positional encoding", "Multi-head attention", "Add & Norm", "Feed-forward network", "Add & Norm", "Encoder output"],
     "example": "the sentence 'the cat sat'"},
    {"id": "training", "keys": r"backpropagation|training (a|of) neural|gradient descent|optimi[sz]ation|loss function",
     "title": "One training iteration of a neural network", "type": "flow",
     "steps": ["Mini-batch", "Forward pass", "Loss computation", "Backward pass (gradients)", "Weight update", "Next mini-batch"],
     "example": "a mini-batch of 32 images"},
    {"id": "perceptron", "keys": r"perceptron|artificial neuron|activation function",
     "title": "Artificial neuron", "type": "graph",
     "nodes": ["x1", "x2", "x3", "Weighted sum + bias", "Activation function", "Output y"],
     "edges": [("x1", "Weighted sum + bias"), ("x2", "Weighted sum + bias"), ("x3", "Weighted sum + bias"),
               ("Weighted sum + bias", "Activation function"), ("Activation function", "Output y")], "example": "inputs (1, 0, 1)"},
    # --- machine learning algorithms (specific topics first, so they win over the general ML workflow)
    {"id": "knn", "keys": r"nearest neighbo|\bknn\b|k-d tree|ball tree",
     "title": "k-nearest neighbours classification", "type": "flow",
     "steps": ["Labelled training data", "New query point", "Compute distances", "Select k nearest neighbours", "Majority vote",
               "Predicted class"], "example": "a new flower with petal length 4.5 cm and width 1.5 cm"},
    {"id": "kmeans", "keys": r"k-?means|clustering fundamentals|cluster analysis|unsupervised (learning|models)",
     "title": "k-means clustering algorithm", "type": "flow",
     "steps": ["Choose k", "Initialise k centroids", "Assign each point to nearest centroid", "Recompute centroids",
               "Check convergence", "Final clusters"], "example": "six customers grouped into k = 2 segments"},
    {"id": "hierarchical", "keys": r"hierarchical clustering|agglomerative|dendrogram",
     "title": "Agglomerative hierarchical clustering", "type": "flow",
     "steps": ["Start: each point is a cluster", "Compute distance matrix", "Merge the two closest clusters",
               "Update distance matrix", "Repeat until one cluster", "Cut the dendrogram"], "example": "five documents"},
    {"id": "label_propagation", "keys": r"label propagation|label spreading|graph-based semi|markov random walk|manifold learning",
     "title": "Graph-based label propagation", "type": "flow",
     "steps": ["Build similarity graph", "Compute affinity matrix W", "Initialise labels of labelled nodes",
               "Propagate labels to neighbours", "Clamp labelled nodes", "Repeat until convergence"],
     "example": "a citation graph of 20 papers with 3 labelled"},
    {"id": "self_training", "keys": r"semi-?\s?supervised|self-training|pseudo-label|transductive|\bs3vm\b|\bcple\b",
     "title": "Self-training for semi-supervised learning", "type": "flow",
     "steps": ["Small labelled set", "Train classifier", "Predict labels of unlabelled data", "Select confident predictions",
               "Add pseudo-labelled samples", "Retrain classifier"], "example": "500 labelled and 50,000 unlabelled e-mails"},
    {"id": "svm", "keys": r"support vector|\bsvm\b|maximum[- ]margin|kernel trick",
     "title": "Support vector machine classification", "type": "flow",
     "steps": ["Training data", "Map to feature space (kernel)", "Find maximum-margin hyperplane", "Identify support vectors",
               "Classify new point"], "example": "separating spam from non-spam e-mails"},
    {"id": "decision_tree", "keys": r"decision tree|\bid3\b|c4\.5|\bcart\b|information gain|gini",
     "title": "Building a decision tree", "type": "flow",
     "steps": ["Training data", "Select best attribute (information gain)", "Split the node", "Repeat on each child node",
               "Stop at pure or small node", "Leaf predicts class"], "example": "deciding whether to play tennis"},
    # --- big data and cloud
    {"id": "mapreduce", "keys": r"map ?reduce|\bmappers?\b|\breducers?\b|map and reduce",
     "title": "MapReduce data flow", "type": "flow",
     "steps": ["Input data", "Input splits", "Map", "Shuffle and sort", "Reduce", "Output"],
     "example": "counting word frequencies in 1 TB of log files"},
    {"id": "hdfs", "keys": r"\bhdfs\b|namenode|datanode|hadoop distributed file|hadoop file ?system",
     "title": "HDFS architecture", "type": "graph",
     "nodes": ["Client", "NameNode", "DataNode 1", "DataNode 2", "DataNode 3"],
     "edges": [("Client", "NameNode"), ("Client", "DataNode 1"), ("DataNode 1", "DataNode 2"), ("DataNode 2", "DataNode 3"),
               ("NameNode", "DataNode 1")], "example": "writing a 256 MB file with replication factor 3"},
    {"id": "yarn", "keys": r"\byarn\b|resource ?manager|node ?manager|application ?master",
     "title": "YARN application execution", "type": "flow",
     "steps": ["Client submits job", "ResourceManager", "NodeManager launches ApplicationMaster", "ApplicationMaster requests containers",
               "Containers run tasks", "Job completes"], "example": "a MapReduce word-count job"},
    {"id": "cloud_models", "keys": r"service models|\bsaas\b|\bpaas\b|\biaas\b|cloud (computing )?architecture|foundations of cloud",
     "title": "Cloud service model stack", "type": "flow",
     "steps": ["Software as a Service (SaaS)", "Platform as a Service (PaaS)", "Infrastructure as a Service (IaaS)",
               "Virtualisation layer", "Physical hardware"], "example": "hosting an online exam portal"},
    # --- AI foundations and ethics
    {"id": "responsible_ai", "keys": r"responsible ai|ai ethics|ethical (issues|concerns|case)|fairness|ai governance|algorithmic bias",
     "title": "Responsible AI lifecycle", "type": "flow",
     "steps": ["Problem definition", "Data collection", "Bias and fairness checks", "Model development", "Explainability review",
               "Deployment", "Monitoring and audit"], "example": "an AI system that shortlists job applicants"},
    {"id": "search_agent", "keys": r"search strateg|problem[- ]solving agent|state[- ]space|uninformed search|informed search|heuristic search",
     "title": "Problem-solving agent", "type": "flow",
     "steps": ["Initial state", "Goal formulation", "Problem formulation", "Search", "Solution", "Execution"],
     "example": "finding a route from Arad to Bucharest"},
    {"id": "intelligent_agent", "keys": r"intelligent agents?|rational agents?|agent architecture|agents? and environments?",
     "title": "Intelligent agent and its environment", "type": "graph",
     "nodes": ["Environment", "Sensors", "Agent program", "Actuators"],
     "edges": [("Environment", "Sensors"), ("Sensors", "Agent program"), ("Agent program", "Actuators"), ("Actuators", "Environment")],
     "example": "an automated vacuum cleaner"},
    {"id": "ml_pipeline", "keys": r"machine learning|data pre-?processing|feature (extraction|engineering)|model (evaluation|selection)",
     "title": "Supervised machine learning workflow", "type": "flow",
     "steps": ["Data collection", "Pre-processing", "Feature extraction", "Model training", "Validation", "Deployment"],
     "example": "predicting house prices from listings"},
    {"id": "osi", "keys": r"\bosi\b|reference model|layered architecture",
     "title": "OSI reference model", "type": "flow",
     "steps": ["Application", "Presentation", "Session", "Transport", "Network", "Data link", "Physical"],
     "example": "a web page request"},
    {"id": "tcpip", "keys": r"tcp/ip|internet protocol suite",
     "title": "TCP/IP protocol stack", "type": "flow", "steps": ["Application", "Transport", "Internet", "Network access"],
     "example": "sending an e-mail"},
    {"id": "compiler", "keys": r"compiler|lexical analy|syntax analy|parsing",
     "title": "Phases of a compiler", "type": "flow",
     "steps": ["Source program", "Lexical analysis", "Syntax analysis", "Semantic analysis", "Intermediate code", "Code optimisation", "Code generation"],
     "example": "the statement a = b + c * 2"},
    {"id": "sdlc", "keys": r"software development life|\bsdlc|waterfall|software process",
     "title": "Software development life cycle", "type": "flow",
     "steps": ["Requirements", "Design", "Implementation", "Testing", "Deployment", "Maintenance"],
     "example": "a library management system"},
    {"id": "process_states", "keys": r"process state|process management|process scheduling|cpu scheduling",
     "title": "Process state diagram", "type": "graph",
     "nodes": ["New", "Ready", "Running", "Waiting", "Terminated"],
     "edges": [("New", "Ready"), ("Ready", "Running"), ("Running", "Waiting"), ("Waiting", "Ready"),
               ("Running", "Ready"), ("Running", "Terminated")], "example": "a process that requests disk I/O"},
    {"id": "dbms_schema", "keys": r"three[- ]schema|data independence|dbms architecture|database architecture",
     "title": "Three-schema architecture of a DBMS", "type": "flow",
     "steps": ["External level (views)", "Conceptual level", "Internal level", "Stored database"],
     "example": "a student querying their marks"},
]


def build_drawn(title: str, band: int, target: str, family: str) -> Optional[Dict[str, Any]]:
    """The other form of diagram question: the student DRAWS the labelled diagram (no figure is given)."""
    if band < 5:
        return None
    first = title.split()[0]
    t = title if (first.isupper() or any(ch.isupper() for ch in first[1:])) else title[0].lower() + title[1:]
    long = band >= 10
    text = {
        "L1": f"Describe the {t} with a neat labelled diagram{', covering the purpose of every block' if long else ''}.",
        "L2": f"Explain the {t} with a neat labelled diagram, covering the role of each block{' and how the blocks work together' if long else ''}.",
        "L3": f"Sketch a neat labelled diagram of the {t}, with the role of each block{' and one example of how it is used' if long else ''}.",
        "L4": f"Examine the {t} with a neat labelled diagram, covering how each block depends on the one before it"
              f"{' and what fails if one block is missing' if long else ''}.",
    }.get(target)
    if not text:
        return None
    return {"question_text": text, "kind": "diagram", "figure": None, "diagram_required": True,
            "answer_points": ["neat labelled diagram", "role of each block"], "family": family}


def build_components(title: str, parts: List[str], band: int, target: str, rng: random.Random,
                     noun: str = "elements") -> Optional[Dict[str, Any]]:
    """Works for ANY course plan: a figure of a topic and the elements the course plan lists under it (or the types
    the notes list), with two of them blanked as P and Q. Used when no standard figure template matches the topic."""
    parts = [p for p in parts if 3 <= len(p) and len(p.split()) <= 5][:6]
    if len(parts) < 3 or band < 5:
        return None
    i, j = sorted(rng.sample(range(len(parts)), 2))
    shown = ["P" if k == i else "Q" if k == j else p for k, p in enumerate(parts)]
    figure = {"type": "graph", "title": title, "directed": True, "nodes": [title] + shown,
              "edges": [{"from": title, "to": s, "weight": None} for s in shown]}
    names = [parts[i], parts[j]]
    pts = [f"P = {names[0]}", f"Q = {names[1]}"]
    # sentence case inside the question; acronyms and names like HDFS or MapReduce stay as written
    t = " ".join(w if (w.isupper() or any(ch.isupper() for ch in w[1:])) else w.lower() for w in title.split())
    t = re.sub(rf"^{re.escape(noun)} of\s+", "", t, flags=re.I)      # "types of types of X" -> "types of X"
    lead = f"The figure shows the {noun} of {t}, with two of them marked P and Q."
    if target == "L1":
        text = (f"{lead} Name the {noun} P and Q, with the purpose of each one." if band == 5 else
                f"{lead} Describe every one of the {noun} shown in the figure, including the names of P and Q.")
        kp = pts + ["purpose of each element"]
    elif target == "L2":
        text = (f"{lead} Explain the role of P and Q, naming both." if band == 5 else
                f"{lead} Explain the role of every one of the {noun} in the figure, including the names and roles of P and Q.")
        kp = pts + ["role of each element"]
    elif target == "L3":
        text = (f"{lead} Use the figure to show how these {noun} appear in a real system of your choice, naming P and Q."
                if band == 5 else
                f"{lead} Use the figure to show, with a real system of your choice, how each of the {noun} is applied, "
                f"including the names of P and Q.")
        kp = pts + ["real system", "application of each element"]
    else:
        text = (f"{lead} Analyze how the {noun} relate to one another, naming P and Q first." if band == 5 else
                f"{lead} Analyze how the {noun} relate to one another, including the names of P and Q and the "
                f"effect on {t} if P is missing.")
        kp = pts + ["dependencies", "effect of a missing element"]
    return {"question_text": text, "kind": "diagram", "figure": figure, "diagram_required": True,
            "answer_points": kp, "family": f"diagram:{noun}:{t.lower()[:40]}"}


def match_template(topic_text: str, used: set) -> Optional[Dict[str, Any]]:
    low = (topic_text or "").lower()
    for t in TEMPLATES:
        if t["id"] not in used and re.search(t["keys"], low):
            return t
    return None


def build(template: Dict[str, Any], band: int, target: str, rng: random.Random) -> Optional[Dict[str, Any]]:
    """One diagram-based question (text, figure spec, answer points) at the target Bloom level."""
    if template["type"] == "flow":
        items = list(template["steps"])
    else:
        items = list(template["nodes"])
    inner = list(range(1, len(items) - 1)) or list(range(len(items)))
    if len(inner) < 2:
        return None
    p, q = sorted(rng.sample(inner, 2))
    hidden = {p: "P", q: "Q"}
    shown = [hidden.get(i, x) for i, x in enumerate(items)]
    if template["type"] == "flow":
        figure = {"type": "flow", "title": template["title"], "steps": shown}
    else:
        ren = dict(zip(items, shown))
        figure = {"type": "graph", "title": template["title"], "directed": True, "nodes": shown,
                  "edges": [{"from": ren[a], "to": ren[b], "weight": None} for a, b in template["edges"]]}
    first = template["title"].split()[0]
    keep = first.isupper() or any(ch.isupper() for ch in first[1:])      # HDFS, MapReduce, YARN stay as written
    title = template["title"] if keep else template["title"][0].lower() + template["title"][1:]
    ex = template.get("example", "a typical input")
    names = [items[p], items[q]]
    pts = [f"P = {names[0]}", f"Q = {names[1]}"]
    lead = f"The figure shows the {title} with two blocks marked P and Q."
    # one Bloom keyword per question, from the faculty's table: name (L1), explain (L2), use (L3), examine/analyze (L4)
    if band == 2:
        if target == "L4":
            text = f"{lead} Identify the blocks P and Q from their place in the flow."
        elif target == "L3":
            text = f"{lead} Use the order of the stages to name the blocks P and Q."
        else:
            text = f"{lead} Name the blocks P and Q."
        kind_pts = pts
    elif target == "L1" and band == 5:
        text = f"{lead} Name the blocks P and Q, with the function of each block in the figure."
        kind_pts = pts + ["function of P", "function of Q"]
    elif target == "L2" and band == 5:
        text = f"{lead} Explain the function of each of the blocks P and Q in the figure, naming both blocks."
        kind_pts = pts + ["function of P", "function of Q"]
    elif target == "L3" and band == 5:
        text = f"{lead} Use the figure to trace how {ex} is processed through every block, naming the blocks P and Q."
        kind_pts = pts + [f"trace of {ex} through each block"]
    elif target == "L4" and band == 5:
        text = f"{lead} Examine how the output of block P affects the blocks that follow it, naming P and Q first."
        kind_pts = pts + ["dependency of later blocks on P"]
    elif band == 10 and target == "L1":
        text = f"{lead} Describe the role of every block in the figure, including the names of the blocks P and Q."
        kind_pts = pts + ["role of each block"]
    elif band == 10 and target == "L2":
        text = f"{lead} Explain the role of every block in the figure, including the names and functions of the blocks P and Q."
        kind_pts = pts + ["role of each block"]
    elif band == 10 and target == "L3":
        text = (f"{lead} Use the figure to trace, step by step, how {ex} is processed, naming the blocks P and Q "
                f"and stating the output of each block.")
        kind_pts = pts + [f"step-by-step trace of {ex}", "output of each block"]
    else:
        text = (f"{lead} Analyze how each block depends on the output of the previous one, including the names of P and Q "
                f"and the effect on the final output if block P performs poorly.")
        kind_pts = pts + ["dependencies between blocks", f"effect of a poor {names[0]}"]
    return {"question_text": text, "kind": "diagram", "figure": figure, "diagram_required": True,
            "answer_points": kind_pts, "family": f"diagram:{template['id']}"}
