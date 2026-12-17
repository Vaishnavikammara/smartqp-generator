"""
Scenario-based question templates (Bloom L3 Apply and L4 Analyse).

A scenario places the syllabus topic inside a concrete, realistic situation so the
student must apply or analyse rather than recall. Scenarios are chosen by matching
their tags against the topic and course name; one that shares no term with the
topic is used only when the course domain matches, so a CNN question is never set
in a database scenario. Templates avoid L5/L6 command words (evaluate, justify,
design, recommend) because papers are capped at L4.
"""
from __future__ import annotations

import random
import re
from typing import Dict, List, Optional, Tuple

# (domain regex on course name, [(situation, tags)])
SCENARIOS: List[Tuple[str, List[Tuple[str, set]]]] = [
    (r"deep learning|neural|machine learning|artificial intelligence|\bai\b|data science", [
        ("segmenting 10,000 retail customers into groups for targeted offers using their purchase history",
         {"cluste", "means", "kmeans", "centro", "unsupe", "segmen", "mixtur", "gaussi", "spectr", "hierar", "fundam"}),
        ("detecting unusual pick-up locations in a city taxi fleet's GPS data, where dense areas and outliers matter",
         {"dbscan", "densit", "outlie", "noise", "spatia"}),
        ("building a product recommender that finds the most similar items among 200,000 products",
         {"neares", "neighb", "knn", "distan", "simila", "tree", "ball", "dimens"}),
        ("training a ticket classifier when only 500 of 50,000 support tickets carry labels",
         {"semi", "superv", "self", "transd", "unlabe", "label", "s3vm", "contra", "pessim", "likeli", "graph", "propag", "spread"}),
        ("mapping 8,000 customer profiles onto a 2-D grid so that marketing staff can see which customers are alike",
         {"kohone", "soms", "som", "organi", "maps", "map", "compet", "neuron", "grid", "topolo"}),
        ("arranging 3,000 news articles on a map where similar articles sit next to each other",
         {"kohone", "soms", "som", "organi", "maps", "topolo", "compet"}),
        ("linking 20,000 research papers by citations to label their subject areas when only 300 are labelled",
         {"semi", "superv", "graph", "propag", "spread", "markov", "random", "walks", "manifo", "regula", "label", "unlabe"}),
        ("comparing three clusterings of 1,500 flower measurements against the known species labels",
         {"evalua", "ground", "truth", "purity", "homoge", "comple", "rand", "silhou", "metric", "index"}),
        ("building a spam filter for a college mail server where only 2% of messages have been marked by users",
         {"semi", "self", "co", "unlabe", "label", "transd", "s3vm", "superv"}),
        ("classifying 1 lakh hospital discharge notes when doctors have labelled only 400 of them",
         {"semi", "genera", "gaussi", "mixtur", "unlabe", "contra", "pessim", "likeli", "transd", "traini"}),
        ("grouping 5,000 songs into moods for a music app using tempo, energy and loudness",
         {"cluste", "means", "kmeans", "hierar", "spectr", "gaussi", "mixtur", "unsupe", "fundam"}),
        ("finding communities among 2,000 students from their messaging graph",
         {"spectr", "graph", "cluste", "hierar", "linkag", "unsupe"}),
        ("flagging patients at high risk of diabetes from routine blood-test results at a district hospital",
         {"diseas", "predic", "health", "patien", "diagno", "risk", "medica", "clinic"}),
        ("building a decision support tool that suggests antibiotics to doctors in a busy clinic",
         {"clinic", "decisi", "suppor", "doctor", "health", "medica", "recomm"}),
        ("recommending a personalised diet and exercise plan to each user of a fitness app",
         {"person", "health", "recomm", "fitnes", "diet"}),
        ("adding a customer-service chatbot to a bank's website that answers account questions",
         {"chatbo", "conver", "dialog", "bot", "bots", "virtua", "assist", "langua"}),
        ("adding a voice assistant to a car dashboard that takes spoken commands while driving",
         {"voice", "assist", "speech", "spoken", "virtua"}),
        ("recognising products from camera images at a supermarket self-checkout",
         {"image", "recogn", "vision", "object", "detect", "camera"}),
        ("auditing a hiring model that shortlists job applicants for unfair treatment of women",
         {"bias", "fairne", "ethica", "ethics", "respon", "accoun", "transp", "discri"}),
        ("building a model that classifies chest X-ray images as normal or pneumonia from 5,000 labelled scans",
         {"image", "cnn", "convol", "classi", "pooling", "filter", "featur", "transf", "pretra", "train", "overfi", "regula"}),
        ("forecasting next-day electricity demand from three years of hourly smart-meter readings",
         {"recurr", "rnn", "lstm", "gru", "sequen", "time", "series", "forec", "predic", "regres"}),
        ("detecting fraudulent card transactions where only 0.5% of the 200,000 records are fraud",
         {"imbala", "classi", "loss", "metric", "precis", "recall", "thresh", "logist", "decisi", "ensemb"}),
        ("training a network whose training loss falls steadily while the validation loss starts rising after epoch 12",
         {"overfi", "regula", "dropou", "early", "valida", "genera", "batch", "normal", "weight", "decay"}),
        ("training a deep network on a laptop GPU where the loss oscillates and sometimes becomes NaN",
         {"gradie", "descen", "optimi", "learni", "rate", "moment", "adam", "rmspro", "vanish", "explod", "initia"}),
        ("summarising customer support tickets written in English and Hindi",
         {"attent", "transf", "encode", "decode", "langua", "text", "embedd", "token", "sequen", "seq2se"}),
        ("generating realistic product images for an online catalogue",
         {"genera", "advers", "gan", "autoen", "variat", "latent", "decode", "encode"}),
    ]),
    (r"agent|agentic|llm|large language|generative ai|langchain|langgraph|autogen|crewai", [
        ("building a customer-support assistant that looks up order status, refunds and delivery dates through company APIs",
         {"tool", "functi", "call", "api", "agent", "openai", "prompt", "async"}),
        ("automating a literature review with researcher, writer and reviewer agents that must agree on a final summary",
         {"multi", "crew", "crewai", "collab", "messag", "role", "persona", "memory", "task"}),
        ("running an invoice-processing workflow that must resume correctly after a server restart",
         {"state", "graph", "node", "edge", "reduce", "checkp", "persis", "langgr", "workfl", "supers"}),
        ("connecting a team assistant to calendars, files and ticketing systems held on different servers",
         {"mcp", "contex", "protoc", "server", "client", "fragme"}),
        ("coordinating delivery robots in a warehouse that share one task list",
         {"robot", "multi", "coordi", "plan"}),
    ]),
    (r"image|vision|signal|video|multimedia", [
        ("inspecting printed circuit boards on a production line for missing or misaligned components",
         {"segmen", "thresh", "edge", "morpho", "detect", "featur", "templa", "match", "region"}),
        ("enhancing night-time CCTV frames that are dark and grainy before number-plate recognition",
         {"enhanc", "histog", "contra", "noise", "filter", "smooth", "spatia", "freque", "denois", "equali"}),
        ("counting blood cells in a microscope image where many cells touch each other",
         {"segmen", "waters", "morpho", "thresh", "otsu", "region", "label", "connec", "erosio", "dilati"}),
        ("compressing satellite images for transmission over a low-bandwidth link without losing field boundaries",
         {"compre", "coding", "huffma", "transf", "wavele", "dct", "jpeg", "redund", "encodi"}),
        ("restoring motion-blurred photographs taken from a moving vehicle",
         {"restor", "degrad", "blur", "invers", "wiener", "noise", "filter", "freque", "fourie"}),
        ("recognising handwritten digits on bank cheques scanned at 200 dpi",
         {"featur", "extrac", "descri", "classi", "recogn", "textur", "shape", "repres", "boundar"}),
    ]),
    (r"network|communication|internet|tcp|wireless", [
        ("setting up the network for a campus of 600 hosts spread across four departments",
         {"addres", "subnet", "ip", "routin", "switch", "vlan", "topolo", "lan"}),
        ("running a video-conferencing service over a link that drops 2% of packets during peak hours",
         {"transp", "tcp", "udp", "conges", "flow", "contro", "relia", "retran", "qos"}),
        ("connecting three branch offices of a bank so that a single link failure does not cut any branch off",
         {"routin", "path", "dijkst", "distan", "vector", "link", "state", "topolo", "redund"}),
    ]),
    (r"operating system|\bos\b|system programming", [
        ("a web server that must serve 200 concurrent requests on a 4-core machine",
         {"proces", "thread", "schedu", "cpu", "concur", "synchr", "semaph", "mutex"}),
        ("an embedded controller with only 64 KB of RAM running five periodic tasks",
         {"memory", "paging", "segmen", "virtua", "replac", "schedu", "real", "time"}),
        ("a banking application in which two transfers lock the same pair of accounts in opposite order",
         {"deadlo", "resour", "alloca", "banker", "synchr", "lock", "semaph"}),
    ]),
    (r"database|dbms|data management|sql", [
        ("a hospital management system that records patients, doctors, appointments and prescriptions",
         {"entity", "relati", "er", "schema", "normal", "key", "depend", "design"}),
        ("an online bookstore where 500 customers may update the same stock table at the same time",
         {"transa", "concur", "lock", "serial", "acid", "recove", "isolat"}),
    ]),
    (r"software|engineering|object|uml|agile", [
        ("developing a food-delivery mobile app for a city of two million people within six months",
         {"requir", "proces", "model", "agile", "scrum", "plan", "estima", "uml", "use", "case"}),
    ]),
]
# Short realistic tasks (gerund phrases) used inside template questions: "Apply X to {task}".
TASKS: List[Tuple[str, List[Tuple[str, set]]]] = [
    (r"agent|agentic|llm|large language|generative ai|langchain|langgraph|autogen|crewai|prompt", [
        ("answering customer order-status queries from a company database", {"tool", "functi", "call", "api", "databa", "agent", "query", "rag", "openai", "prompt"}),
        ("booking a trip by calling flight, hotel and payment APIs", {"api", "tool", "async", "parall", "sequen", "functi", "call", "workfl", "execut"}),
        ("summarising ten research papers with researcher, writer and reviewer agents", {"multi", "crew", "crewai", "agents", "collab", "role", "persona", "task", "memory", "messag"}),
        ("processing supplier invoices from e-mail into the accounting system", {"workfl", "pipeli", "struct", "output", "pydant", "state", "graph", "node", "edge", "reduce"}),
        ("filling an online form automatically and checking the confirmation page", {"playwr", "web", "automa", "browse", "langgr", "checkp", "persis"}),
        ("coordinating warehouse robots that pick and deliver orders", {"robot", "multi", "coordi", "messag", "plan"}),
        ("flagging suspicious card transactions and explaining each alert", {"financ", "fraud", "alert", "explai"}),
        ("balancing electricity demand across a smart-city energy grid", {"smart", "city", "cities", "energy", "grid"}),
        ("connecting an assistant to a company calendar and file server through MCP", {"mcp", "contex", "protoc", "server", "client", "fragme"}),
        ("running a two-agent code review in which one agent writes code and the other critiques it", {"autoge", "messag", "conver", "agent", "single", "multip"}),
        ("setting up a development environment for a new agent project on a team laptop", {"settin", "enviro", "git", "cursor", "ide", "instal", "windows", "mac"}),
    ]),
    (r"deep learning|neural|machine learning|artificial intelligence|\bai\b|data science", [
        ("grouping 10,000 retail customers by their purchase behaviour", {"cluste", "means", "kmeans", "centro", "unsupe", "segmen", "mixtur", "gaussi", "spectr", "fundam"}),
        ("finding dense pick-up zones and outliers in a taxi fleet's GPS points", {"dbscan", "densit", "outlie", "noise", "spatia", "cluste"}),
        ("recommending similar products from a customer's past purchases", {"neares", "neighb", "knn", "distan", "simila", "tree", "ball", "dimens"}),
        ("grouping news articles by topic without any labels", {"hierar", "dendro", "linkag", "agglom", "spectr", "unsupe"}),
        ("checking how well a clustering of flower measurements matches the known species", {"evalua", "ground", "truth", "purity", "homoge", "silhou", "rand", "metric"}),
        ("labelling 50,000 support tickets when only 500 are labelled", {"semi", "self", "traini", "co", "transd", "unlabe", "label", "s3vm", "contra", "pessim", "likeli"}),
        ("detecting spam e-mails when only 2% of the messages are labelled", {"semi", "self", "co", "unlabe", "label", "transd", "s3vm", "superv"}),
        ("classifying web pages using both their text and their incoming links, with few labelled pages", {"co", "traini", "view", "semi", "unlabe", "label"}),
        ("tagging skin-lesion photos when dermatologists have labelled only 300 of 20,000 images", {"semi", "genera", "gaussi", "mixtur", "unlabe", "contra", "pessim", "likeli", "transd"}),
        ("grouping songs by tempo, energy and loudness for playlist generation", {"cluste", "means", "kmeans", "hierar", "spectr", "gaussi", "mixtur", "unsupe"}),
        ("finding communities of friends in a social network graph", {"spectr", "graph", "cluste", "hierar", "linkag", "unsupe"}),
        ("reducing a photo to 16 colours by grouping similar pixel colours", {"means", "kmeans", "centro", "cluste", "quanti"}),
        ("predicting diabetes risk from patients' routine blood tests", {"diseas", "predic", "health", "patien", "diagno", "medica"}),
        ("suggesting antibiotics to doctors in a busy clinic", {"clinic", "decisi", "suppor", "doctor", "health"}),
        ("answering customers' account questions through a bank chatbot", {"chatbo", "conver", "dialog", "assist", "bot"}),
        ("taking spoken commands from a driver through an in-car voice assistant", {"voice", "assist", "speech", "spoken"}),
        ("checking a hiring model for unfair treatment of women applicants", {"bias", "fairne", "ethica", "ethics", "respon"}),
        ("classifying chest X-ray images as normal or pneumonia", {"image", "cnn", "convol", "classi", "poolin", "filter", "transf"}),
        ("forecasting next-day electricity demand from hourly readings", {"recurr", "rnn", "lstm", "gru", "sequen", "time", "series", "forec"}),
        ("detecting fraudulent card transactions", {"imbala", "classi", "loss", "metric", "precis", "recall", "thresh"}),
        ("training a network whose validation loss rises after a few epochs", {"overfi", "regula", "dropou", "early", "valida", "batch", "normal"}),
        ("generating product images for an online catalogue", {"genera", "advers", "gan", "autoen", "latent"}),
        ("translating customer reviews from Hindi to English", {"attent", "transf", "encode", "decode", "langua", "embedd", "seq2se"}),
    ]),
    (r"image|vision|signal|video|multimedia", [
        ("inspecting printed circuit boards for missing components", {"segmen", "thresh", "edge", "morpho", "detect", "featur"}),
        ("enhancing dark night-time CCTV frames", {"enhanc", "histog", "contra", "noise", "filter", "smooth"}),
        ("counting touching blood cells in a microscope image", {"segmen", "waters", "morpho", "region", "label"}),
        ("compressing satellite images for a low-bandwidth link", {"compre", "coding", "huffma", "wavele", "dct"}),
    ]),
    (r"network|communication|internet|tcp", [
        ("connecting four departments of a 600-host campus", {"addres", "subnet", "routin", "switch", "vlan", "topolo"}),
        ("streaming video over a link that drops 2% of packets", {"transp", "tcp", "udp", "conges", "flow", "relia"}),
    ]),
    (r"operating system|\bos\b", [
        ("serving 200 concurrent web requests on a 4-core machine", {"proces", "thread", "schedu", "concur", "synchr", "semaph"}),
        ("running five periodic tasks on a controller with 64 KB of RAM", {"memory", "paging", "virtua", "replac", "schedu"}),
    ]),
    (r"database|dbms|sql", [
        ("recording patients, doctors and appointments in a hospital", {"entity", "relati", "schema", "normal", "key"}),
        ("letting 500 customers update the same stock table at once", {"transa", "concur", "lock", "serial", "acid"}),
    ]),
]
TASKS = [(pat, [(t, {x[:6] for x in tags}) for t, tags in items]) for pat, items in TASKS]


def pick_task(course: str, topic_text: str, rng: random.Random, topic_title: str = "",
              avoid: Optional[set] = None, forbid: Optional[set] = None) -> Optional[str]:
    """A short realistic task suited to the course and topic, for template questions.
    Tasks in `avoid` (used recently) are taken only when no other task fits."""
    low = (course or "").lower()
    pools = [items for pat, items in TASKS if re.search(pat, low)]
    pool = [t for items in pools for t in items]
    if not pool:
        return None
    for stems in (_stems(topic_title), _stems(topic_text)):
        hits = [t for t in pool if stems & t[1]]
        if hits:
            hits = [t for t in hits if t[0] not in (forbid or set())]   # story already in this set: never
            if not hits:
                return None
            fresh = [t for t in hits if t[0] not in (avoid or set())]
            hits = fresh or hits
            top = max(len(stems & t[1]) for t in hits)
            return rng.choice([t for t in hits if len(stems & t[1]) == top])[0]
    return None   # no task suits this topic: templates that need a task are skipped (no mismatched tasks)


# tags are compared as 6-letter stems, like topic words
SCENARIOS = [(pat, [(sit, {t[:6] for t in tags}) for sit, tags in items]) for pat, items in SCENARIOS]

FALLBACK = [
    ("a mid-sized company that wants to automate a manual process using the methods of this course", set()),
]


def _stems(s: str) -> set:
    low = re.sub(r"\btransformations?\b", "xformation", (s or "").lower())   # not "transfer" / "transformer"
    return {w[:6] for w in re.sub(r"[^a-z0-9 ]+", " ", low).split() if len(w) > 2}


# words too general to tie a topic to a situation
_WEAK_STEMS = {"featur", "map", "maps", "real", "world", "clean", "proble", "learni", "approa", "differ", "traini", "model", "models", "data", "method", "techni", "system", "based",
               "genera", "networ", "algori", "fundam", "introd", "basic", "concep", "using", "applic"}


def pick_situation(course: str, topic_text: str, rng: random.Random, topic_title: str = "", avoid: Optional[set] = None,
                   context: str = "") -> Optional[str]:
    """A situation that suits both the course domain and the topic, or None when nothing fits.
    The topic's own title is matched first, so a subtopic word alone does not pick the scenario."""
    low = (course or "").lower()
    title_stems = _stems(topic_title)
    avoid = avoid or set()
    in_domain = [s for pat, items in SCENARIOS if re.search(pat, low) for s in items]
    fresh = [s for s in in_domain if s[0] not in avoid]
    in_domain = fresh or in_domain        # prefer a situation not yet used in this paper
    if title_stems:
        # scenarios from the course's own field first; other fields only when the course matches none.
        # The BEST-matching situation is used even if it appeared before: a fresh but poorly matching
        # situation ("training a deep network" for semi-supervised learning) reads as nonsense.
        title_stems = title_stems - _WEAK_STEMS
        all_domain = [s for pat, items in SCENARIOS if re.search(pat, low) for s in items]
        every = all_domain or [s for _, items in SCENARIOS for s in items]
        # the topic's leading words name the method ("transductive" in "Transductive learning via regularized
        # least squares"), so a match on them counts more than a match on a later word
        order = [w[:6] for w in re.sub(r"[^a-z0-9 ]+", " ", (topic_title or "").lower()).split() if len(w) > 2]
        order = [w for w in order if w in title_stems]
        weight = {w: (1.5 if i < 1 else 1.0) for i, w in enumerate(order)}
        # the module's subject ("Semi-supervised classification") decides between equally plausible situations:
        # "Regularization with graph" in a semi-supervised module is about graphs of labelled data, not overfitting
        ctx_stems = _stems(context) - _WEAK_STEMS
        score = lambda sc: sum(weight.get(w, 1.0) for w in title_stems & sc[1]) + 0.75 * len(ctx_stems & sc[1])
        by_title = [s for s in every if title_stems & s[1]]
        if by_title:
            top = max(score(s) for s in by_title)
            best = [s for s in by_title if score(s) == top]
            fresh_best = [s for s in best if s[0] not in avoid]
            if fresh_best:
                return rng.choice(fresh_best)[0]
            # every best match is taken (used, or its story is already in this set): a fresh situation that
            # still fits reasonably well beats repeating one
            fresh_ok = [s for s in by_title if s[0] not in avoid and score(s) >= max(1.0, top / 2)]
            if fresh_ok:
                second = max(score(s) for s in fresh_ok)
                return rng.choice([s for s in fresh_ok if score(s) == second])[0]
            return rng.choice(best)[0]
        if topic_title:
            return None
    tstems = _stems(topic_text)
    domain_pool = [s for pat, items in SCENARIOS if re.search(pat, low) for s in items]
    ranked = sorted(domain_pool, key=lambda s: -len(tstems & s[1]))
    best = [s for s in ranked if tstems & s[1]]
    if best:
        top = len(tstems & best[0][1])
        choices = [s for s in best if len(tstems & s[1]) == top]
        return rng.choice(choices)[0]
    # No domain scenario matches the topic: search every domain by topic overlap
    every = [s for _, items in SCENARIOS for s in items]
    scored = [s for s in every if len(tstems & s[1]) >= 2]
    if scored:
        return max(scored, key=lambda s: len(tstems & s[1]))[0]
    return None


# Ways to frame the situation. The engine rotates them so two scenario questions in one set never open
# the same way ("A team is ...", "A start-up is ...", "Segmenting ... is the goal of ...").
def _frames(sit: str) -> List[str]:
    cap = sit[:1].upper() + sit[1:]
    return [
        f"A team is {sit}.",
        f"{cap} is the goal of a new project at a mid-sized company.",
        f"A start-up is {sit}.",
        f"As part of a final-year project, a group of students is {sit}.",
        f"An analytics consultancy has been hired for {sit}.",
        f"The IT department of a large organisation is {sit}.",
    ]


def scenario_candidates(course: str, topic_phrase: str, topic_text: str, subtopics: List[str], band: int,
                        target: Optional[str], rng: random.Random, other: Optional[str] = None,
                        avoid: Optional[set] = None, frame: int = 0,
                        context: str = "") -> List[Tuple[str, str, bool, List[str], str]]:
    """(kind, text, diagram, answer_points, pattern id) for 5- and 10-mark slots.

    Several differently-worded patterns exist for each level; each has an id so the engine treats them
    like templates (a pattern used once in a set is not used again there while others are available).
    Every pattern has exactly one Bloom keyword from the faculty's list."""
    sit = pick_situation(course, topic_text, rng, topic_phrase, avoid, context=context)
    if not sit or band == 2 or target in ("L1", "L2"):
        return []
    t = topic_phrase
    subs = [s for s in subtopics if s][:3]
    frames = _frames(sit)
    lead = frames[frame % len(frames)]
    A, N = "application", "analysis"
    out: List[Tuple[str, str, bool, List[str], str]] = []
    if band == 5:
        out += [
            (A, f"{lead} Apply {t} in this situation, stating the input, each processing step and the expected output.",
             False, [t, "input", "processing steps", "expected output"], "s5_apply"),
            (A, f"{lead} Choose suitable settings of {t} for this case, with a reason for each setting.",
             False, [t, "settings", "reasons"], "s5_choose"),
            (A, f"{lead} Solve this problem with {t}, giving the expected result and one check that it is correct.",
             False, [t, "solution", "check"], "s5_solve"),
            (A, f"{lead} Determine how {t} would be used here, from the raw data to the decision it supports.",
             False, [t, "plan", "data to decision"], "s5_determine"),
            (N, f"{lead} The results obtained with {t} are poorer than expected. Analyze two likely causes related to {t} and how each could be detected.",
             False, [t, "two causes", "detection of each cause"], "s5_analyze"),
            (N, f"{lead} Examine whether {t} suits this case, with two points in favour and two against.",
             False, [t, "points in favour", "points against"], "s5_examine"),
        ]
        if other:
            out.append((N, f"{lead} They are weighing {t} against {other}. Distinguish between the two for this case.",
                        False, [t, other, "differences for the case"], "s5_distinguish"))
    else:
        out += [
            (A, f"{lead} Apply {t} to this case step by step, from the input data to the final output, stating the role of {t} in the solution and any assumption made.",
             False, [t, "role in solution", "step-by-step application", "assumptions"], "s10_apply"),
            (A, f"{lead} Prepare a complete solution with {t} for this case, showing the data preparation, the parameters chosen with reasons and how the output is used.",
             False, [t, "data preparation", "parameters", "use of output"], "s10_prepare"),
            (A, f"{lead} Use {t} to solve this problem, showing the inputs, how they are processed and how the result is checked, with a small worked example.",
             False, [t, "inputs", "processing", "worked example"], "s10_use"),
            (A, f"{lead} Demonstrate, step by step, how {t} would be used here, with the expected output of each step and the main risk at each stage.",
             False, [t, "plan", "outputs", "risks"], "s10_demonstrate"),
            (N, f"{lead} Analyze how {t} would behave in this setting, covering its key components, how they interact and the factors that decide how well it works.",
             False, [t, "components and interactions", "deciding factors"], "s10_analyze"),
            (N, f"{lead} The first results obtained with {t} look wrong. Infer the likely causes, with how each cause shows up in the output and how it could be confirmed.",
             False, [t, "causes", "symptoms", "confirmation"], "s10_infer"),
        ]
        if other:
            out.append((N, f"{lead} They are weighing {t} against {other}. Distinguish between the two approaches for this case in terms of data needs, accuracy and cost, concluding which one to adopt.",
                        False, [t, other, "comparison", "recommendation"], "s10_distinguish"))
        if len(subs) >= 2:
            out.append((N, f"{lead} Examine what would go wrong in this application of {t} if {subs[0]} or {subs[1]} were missing or poorly chosen.",
                        False, [subs[0], subs[1], "failure analysis"], "s10_examine"))
    if target == "L3":
        out = [o for o in out if o[0] == A] or out
    elif target == "L4":
        out = [o for o in out if o[0] == N] or out
    return out
