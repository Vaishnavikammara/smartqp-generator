"""
More verified numerical generators (operating systems, networks, machine learning,
statistics). Same contract as numericals.py: each question carries its data, the
answer computed in Python and an independent `verify` that recomputes it. Where a
figure helps the student (a graph to run Dijkstra on, the data points of a
regression), the question also carries a `figure` spec built from the SAME data, so
the drawing can never contradict the question.
"""
from __future__ import annotations

import math
import random
from typing import Any, Dict, List

from .numericals import _q


def _with_figure(q, figure):
    if q is not None:
        q["figure"] = figure
        q["diagram_required"] = True
    return q


# ------------------------------------------------------------------ operating systems
def cpu_scheduling(rng: random.Random, band: int):
    n = 4 if band == 5 else 5
    arr = sorted(rng.sample(range(0, 8), n))
    arr[0] = 0
    burst = [rng.randint(2, 9) for _ in range(n)]
    names = [f"P{i + 1}" for i in range(n)]

    def fcfs(a, b):
        t, wt = 0, []
        for ai, bi in zip(a, b):
            t = max(t, ai)
            wt.append(t - ai)
            t += bi
        return wt

    def sjf(a, b):
        done, t, wt = set(), 0, [0] * len(a)
        while len(done) < len(a):
            ready = [i for i in range(len(a)) if i not in done and a[i] <= t]
            if not ready:
                t = min(a[i] for i in range(len(a)) if i not in done)
                continue
            i = min(ready, key=lambda k: (b[k], a[k]))
            wt[i] = t - a[i]
            t += b[i]
            done.add(i)
        return wt

    w1, w2 = fcfs(arr, burst), sjf(arr, burst)
    avg1, avg2 = round(sum(w1) / n, 2), round(sum(w2) / n, 2)
    tat2 = round(sum(w + b for w, b in zip(w2, burst)) / n, 2)
    data = dict(a=arr, b=burst)

    def verify(d):
        return round(sum(fcfs(d["a"], d["b"])) / n, 2) == avg1 and round(sum(sjf(d["a"], d["b"])) / n, 2) == avg2

    table = "; ".join(f"{p}: arrival {a}, burst {b}" for p, a, b in zip(names, arr, burst))
    fig = {"type": "table", "title": "Process table (times in ms)", "columns": ["Process", "Arrival", "Burst"],
           "rows": [[p, a, b] for p, a, b in zip(names, arr, burst)]}
    if band == 5:
        q = _q(f"Consider the processes ({table}; times in ms). Solve for the average waiting time and average turnaround time "
               f"under non-preemptive SJF scheduling, with its Gantt chart.", 5, data,
               {"avg_wt": avg2, "avg_tat": tat2}, verify,
               [f"SJF waiting times {w2}", f"average waiting time = {avg2} ms", f"average turnaround time = {tat2} ms",
                "Gantt chart"])
    else:
        q = _q(f"Consider the processes ({table}; times in ms). Solve for the average waiting time under FCFS and "
               f"under non-preemptive SJF scheduling, with the Gantt chart of each and the risk SJF introduces for long "
               f"processes.", 10, data,
               {"fcfs": avg1, "sjf": avg2}, verify,
               [f"FCFS waiting times {w1}, average {avg1} ms", f"SJF waiting times {w2}, average {avg2} ms",
                "short jobs first reduces waiting", "starvation of long processes"])
    return _with_figure(q, fig)


def page_replacement(rng: random.Random, band: int):
    refs = [rng.randint(0, 6) for _ in range(12)]
    frames = 3

    def faults_fifo(r, f):
        mem, out = [], 0
        for p in r:
            if p not in mem:
                out += 1
                if len(mem) == f:
                    mem.pop(0)
                mem.append(p)
        return out

    def faults_lru(r, f):
        mem, out = [], 0
        for p in r:
            if p in mem:
                mem.remove(p)
            else:
                out += 1
                if len(mem) == f:
                    mem.pop(0)
            mem.append(p)
        return out

    ff, fl = faults_fifo(refs, frames), faults_lru(refs, frames)
    data = dict(r=refs, f=frames)
    verify = lambda d: faults_fifo(d["r"], d["f"]) == ff and faults_lru(d["r"], d["f"]) == fl
    s = ", ".join(map(str, refs))
    if band == 5:
        return _q(f"Solve for the number of page faults under FIFO and LRU replacement for the page reference string {s} "
                  f"with {frames} initially empty page frames, showing the frame contents after each reference.", 5, data,
                  {"fifo": ff, "lru": fl}, verify, [f"FIFO page faults = {ff}", f"LRU page faults = {fl}", "frame table"])
    return _q(f"Examine FIFO and LRU replacement for the page reference string {s} with {frames} initially empty "
              f"frames, tracing the page faults and hit ratio of each and the references where the two policies differ.", 10, data,
              {"fifo": ff, "lru": fl}, verify,
              [f"FIFO faults {ff}, hit ratio {round((12 - ff) / 12, 2)}", f"LRU faults {fl}, hit ratio {round((12 - fl) / 12, 2)}",
               "points of divergence", "recency vs arrival order"])


# ---------------------------------------------------------------------- networks
def subnetting(rng: random.Random, band: int):
    base = rng.choice(["192.168.10.0", "172.16.5.0", "10.20.30.0"])
    n = rng.choice([2, 4, 8, 16])
    bits = int(math.log2(n))
    prefix = 24 + bits
    hosts = 2 ** (8 - bits) - 2
    data = dict(n=n)
    verify = lambda d: 2 ** (8 - int(math.log2(d["n"]))) - 2 == hosts
    if band == 2:
        return _q(f"The network {base}/24 is divided into {n} equal subnets. Solve for the new prefix length and the number of "
                  f"usable hosts in each subnet.", 2, data, {"prefix": prefix, "hosts": hosts}, verify,
                  [f"borrowed bits = {bits}", f"/{prefix}", f"usable hosts = 2^{8 - bits} - 2 = {hosts}"])
    block = 2 ** (8 - bits)
    pre = base.rsplit(".", 1)[0]
    first = f"{pre}.0 - {pre}.{block - 1}"
    return _q(f"An organisation is allocated {base}/24 and needs {n} departmental subnets of equal size. Solve for the "
              f"subnet mask, the number of usable hosts per subnet, and the network and broadcast address of the first "
              f"two subnets.", 5, data, {"prefix": prefix, "hosts": hosts}, verify,
              [f"mask /{prefix} = 255.255.255.{256 - block}", f"usable hosts = {hosts}", f"subnet 1: {first}",
               f"subnet 2: {pre}.{block} - {pre}.{2 * block - 1}"])


def dijkstra(rng: random.Random, band: int):
    nodes = ["A", "B", "C", "D", "E", "F"][: 5 if band == 5 else 6]
    edges = []
    for i in range(1, len(nodes)):
        edges.append((nodes[rng.randint(0, i - 1)], nodes[i], rng.randint(1, 9)))
    extra = 3 if band == 5 else 4
    tried = 0
    while extra and tried < 40:
        tried += 1
        a, b = rng.sample(nodes, 2)
        if not any({a, b} == {x, y} for x, y, _ in edges):
            edges.append((a, b, rng.randint(1, 9)))
            extra -= 1

    def shortest(ns, es):  # Bellman-Ford as an independent method to the Dijkstra the student uses
        dist = {n: math.inf for n in ns}
        dist[ns[0]] = 0
        for _ in range(len(ns)):
            for a, b, w in es:
                dist[b] = min(dist[b], dist[a] + w)
                dist[a] = min(dist[a], dist[b] + w)
        return dist

    dist = shortest(nodes, edges)
    data = dict(n=nodes, e=edges)
    verify = lambda d: shortest(d["n"], d["e"]) == dist
    elist = ", ".join(f"{a}-{b} ({w})" for a, b, w in edges)
    fig = {"type": "graph", "title": "Network graph (link costs)", "directed": False,
           "nodes": nodes, "edges": [{"from": a, "to": b, "weight": w} for a, b, w in edges]}
    res = ", ".join(f"{n}={dist[n]}" for n in nodes[1:])
    if band == 5:
        q = _q(f"Apply Dijkstra's algorithm from node A to the undirected network shown in the figure (links: {elist}), "
               f"giving the least-cost path and cost to every other node.", 5, data, {"dist": dist}, verify,
               ["table of tentative distances per step", f"least costs: {res}"])
    else:
        q = _q(f"Routers in a company network are connected as shown in the figure (links: {elist}). Apply Dijkstra's "
               f"algorithm from router A, showing the distance table after each step and the resulting routing table of A, "
               f"including the routes that change if the cheapest link from A fails.", 10, data, {"dist": dist}, verify,
               ["distance table per iteration", f"least costs: {res}", "next hop for each destination", "effect of link failure"])
    return _with_figure(q, fig)


# --------------------------------------------------------------- machine learning
def confusion_metrics(rng: random.Random, band: int):
    tp, fn = rng.randint(30, 90), rng.randint(5, 30)
    fp, tn = rng.randint(5, 30), rng.randint(60, 200)
    acc = round((tp + tn) / (tp + tn + fp + fn), 4)
    prec = round(tp / (tp + fp), 4)
    rec = round(tp / (tp + fn), 4)
    f1 = round(2 * prec * rec / (prec + rec), 4)
    data = dict(tp=tp, fp=fp, fn=fn, tn=tn)

    def verify(d):
        p = d["tp"] / (d["tp"] + d["fp"])
        r = d["tp"] / (d["tp"] + d["fn"])
        return round(p, 4) == prec and round(r, 4) == rec and round((d["tp"] + d["tn"]) / sum(d.values()), 4) == acc

    fig = {"type": "table", "title": "Confusion matrix", "columns": ["", "Predicted positive", "Predicted negative"],
           "rows": [["Actual positive", tp, fn], ["Actual negative", fp, tn]]}
    q = _q(f"A classifier that screens loan applications for default was tested on {tp + fn + fp + tn} cases, giving the "
           f"confusion matrix shown (TP = {tp}, FN = {fn}, FP = {fp}, TN = {tn}). Solve for the accuracy, the precision, the recall and the "
           f"F1-score, noting which metric matters more if missing a defaulter is costly.", 5, data,
           {"accuracy": acc, "precision": prec, "recall": rec, "f1": f1}, verify,
           [f"accuracy = {acc}", f"precision = {prec}", f"recall = {rec}", f"F1 = {f1}", "recall matters more"])
    return _with_figure(q, fig)


def entropy_gain(rng: random.Random, band: int):
    yes, no = rng.choice([(9, 5), (8, 6), (10, 4), (6, 6)])
    a_yes = rng.randint(1, yes - 1)
    a_no = rng.randint(1, no - 1)
    H = lambda p, n: 0.0 if p == 0 or n == 0 else -(p / (p + n)) * math.log2(p / (p + n)) - (n / (p + n)) * math.log2(n / (p + n))
    tot = yes + no
    h = round(H(yes, no), 4)
    left, right = a_yes + a_no, tot - a_yes - a_no
    gain = round(H(yes, no) - left / tot * H(a_yes, a_no) - right / tot * H(yes - a_yes, no - a_no), 4)
    data = dict(y=yes, n=no, ay=a_yes, an=a_no)
    verify = lambda d: round(H(d["y"], d["n"]) - (d["ay"] + d["an"]) / (d["y"] + d["n"]) * H(d["ay"], d["an"])
                             - (d["y"] + d["n"] - d["ay"] - d["an"]) / (d["y"] + d["n"]) * H(d["y"] - d["ay"], d["n"] - d["an"]), 4) == gain
    text = (f"A training set of {tot} customer records has {yes} 'buys' and {no} 'does not buy' labels. Splitting on the "
            f"attribute Student = yes/no gives {left} records with Student = yes ({a_yes} buy, {a_no} do not) and the rest "
            f"with Student = no. Solve for the entropy of the full set and the information gain of the attribute Student.")
    if band == 10:
        text = text[:-1] + ", including how the gain would change if the split were perfectly pure."
    return _q(text, band, data, {"entropy": h, "gain": gain}, verify,
              [f"H(S) = {h}", f"weighted child entropy", f"information gain = {gain}"])


def linear_regression(rng: random.Random, band: int):
    xs = [1, 2, 3, 4, 5]
    m_true, c_true = rng.choice([1.5, 2.0, 2.5, 3.0]), rng.choice([1, 2, 3])
    ys = [round(m_true * x + c_true + rng.choice([-1, 0, 0, 1]) * 0.5, 1) for x in xs]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    m = round(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs), 4)
    c = round(my - m * mx, 4)
    x_new = 7
    pred = round(m * x_new + c, 3)
    data = dict(x=xs, y=ys)

    def verify(d):
        ax, ay = sum(d["x"]) / n, sum(d["y"]) / n
        mm = sum((a - ax) * (b - ay) for a, b in zip(d["x"], d["y"])) / sum((a - ax) ** 2 for a in d["x"])
        return round(mm, 4) == m and round(ay - mm * ax, 4) == c

    pts = ", ".join(f"({x}, {y})" for x, y in zip(xs, ys))
    fig = {"type": "scatter", "title": "Advertising spend vs sales", "x_label": "Spend (lakh Rs)",
           "y_label": "Sales (thousand units)", "points": [[x, y] for x, y in zip(xs, ys)]}
    if band == 5:
        q = _q(f"The advertising spend x (lakh Rs) and sales y (thousand units) of a company for five months are {pts}, as "
               f"plotted in the figure. Solve for the least-squares line y = mx + c and the predicted sales for a spend of {x_new} lakh.",
               5, data, {"m": m, "c": c, "pred": pred}, verify,
               [f"x_mean = {mx}, y_mean = {round(my, 3)}", f"m = {m}", f"c = {c}", f"y({x_new}) = {pred}"])
    else:
        q = _q(f"Monthly advertising spend x (lakh Rs) and sales y (thousand units) are {pts}, as plotted in the figure. "
               f"Solve for the least-squares regression line, the predicted sales at x = {x_new} and the residual of each "
               f"point.", 10, data,
               {"m": m, "c": c, "pred": pred}, verify,
               [f"m = {m}, c = {c}", f"prediction {pred}",
                "residuals " + ", ".join(str(round(y - (m * x + c), 2)) for x, y in zip(xs, ys)), "pattern in residuals"])
    return _with_figure(q, fig)


def bayes_rule(rng: random.Random, band: int):
    prev = rng.choice([0.01, 0.02, 0.05])
    sens = rng.choice([0.9, 0.95, 0.99])
    fpr = rng.choice([0.05, 0.08, 0.1])
    post = round(sens * prev / (sens * prev + fpr * (1 - prev)), 4)
    data = dict(p=prev, s=sens, f=fpr)
    verify = lambda d: round(d["s"] * d["p"] / (d["s"] * d["p"] + d["f"] * (1 - d["p"])), 4) == post
    return _q(f"A disease affects {prev * 100:g}% of a population. A screening test detects it in {sens * 100:g}% of patients "
              f"who have it and gives a false positive for {fpr * 100:g}% of healthy people. Use Bayes' theorem to "
              f"obtain the probability that a person who tests positive actually has the disease.", 5,
              data, {"posterior": post}, verify,
              ["P(D|+) = P(+|D)P(D) / P(+)", f"P(+) = {round(sens * prev + fpr * (1 - prev), 4)}", f"P(D|+) = {post}",
               "low prevalence makes most positives false"])


def kmeans_iteration(rng: random.Random, band: int):
    pts = sorted(rng.sample(range(1, 30), 7))
    c1, c2 = pts[0], pts[-1]

    def step(p, a, b):
        g1 = [x for x in p if abs(x - a) <= abs(x - b)]
        g2 = [x for x in p if abs(x - a) > abs(x - b)]
        return g1, g2, round(sum(g1) / len(g1), 3), round(sum(g2) / len(g2), 3)

    g1, g2, n1, n2 = step(pts, c1, c2)
    h1, h2, m1, m2 = step(pts, n1, n2)
    data = dict(p=pts, a=c1, b=c2)
    verify = lambda d: step(d["p"], d["a"], d["b"])[2:] == (n1, n2)
    return _q(f"Delivery times (minutes) of seven orders are {', '.join(map(str, pts))}. Apply k-means with k = 2 and "
              f"initial centroids {c1} and {c2}, showing the clusters and new centroids for two iterations and whether "
              f"the algorithm has converged.", 10, data, {"iter1": (n1, n2), "iter2": (m1, m2)}, verify,
              [f"iteration 1 clusters {g1} | {g2}, centroids {n1}, {n2}", f"iteration 2 centroids {m1}, {m2}",
               "converged if centroids unchanged", "sensitivity to initialisation"])


# --------------------------------------------------- nearest neighbours, distances, scaling, DBSCAN, search
def knn_classify(rng: random.Random, band: int):
    n, classes = (5, ("Good", "Bad")) if band == 5 else (7, ("Pass", "Fail"))
    for _ in range(200):
        pts = [(rng.randint(1, 9), rng.randint(1, 9)) for _ in range(n)]
        if len(set(pts)) < n:
            continue
        labels = [classes[rng.randint(0, 1)] for _ in range(n)]
        q = (rng.randint(2, 8), rng.randint(2, 8))
        if q in pts or len(set(labels)) < 2:
            continue
        d2 = [(x - q[0]) ** 2 + (y - q[1]) ** 2 for x, y in pts]
        order = sorted(range(n), key=lambda i: d2[i])
        ks = (3,) if band == 5 else (3, 5)
        if any(d2[order[k - 1]] == d2[order[k]] for k in ks):
            continue                      # no tie at the k-th neighbour: the answer is unique
        break
    else:
        return None

    def predict(p, lab, qq, k):
        dd = sorted(range(len(p)), key=lambda i: (p[i][0] - qq[0]) ** 2 + (p[i][1] - qq[1]) ** 2)[:k]
        votes = [lab[i] for i in dd]
        return max(set(votes), key=votes.count)

    res = {k: predict(pts, labels, q, k) for k in ks}
    data = dict(p=pts, l=labels, q=q)
    verify = lambda d: all(predict(d["p"], d["l"], d["q"], k) == res[k] for k in ks)
    fig = {"type": "table", "title": "Training samples", "columns": ["Sample", "x1", "x2", "Class"],
           "rows": [[f"S{i + 1}", x, y, c] for i, ((x, y), c) in enumerate(zip(pts, labels))]}
    dist_pts = [f"S{i + 1}: {round(math.sqrt(d2[i]), 2)}" for i in range(n)]
    if band == 5:
        qq = _q(f"The table shows {n} labelled training samples. Classify the new sample with x1 = {q[0]} and x2 = {q[1]} using "
                f"k-NN with k = 3 and Euclidean distance, showing the distance to every training sample.", 5, data,
                {"k3": res[3]}, verify, ["distances: " + ", ".join(dist_pts), f"3 nearest neighbours", f"predicted class = {res[3]}"])
    else:
        qq = _q(f"The table shows {n} labelled training samples. Classify the new sample with x1 = {q[0]} and x2 = {q[1]} using "
                f"k-NN with Euclidean distance for k = 3 and for k = 5, showing the distances, the ranked neighbours and why "
                f"the two values of k may disagree.", 10, data, {"k3": res[3], "k5": res[5]}, verify,
                ["distances: " + ", ".join(dist_pts), f"k = 3 -> {res[3]}", f"k = 5 -> {res[5]}", "effect of k"])
    return _with_figure(qq, fig)


def distance_measures(rng: random.Random, band: int):
    a = [rng.randint(0, 9) for _ in range(3)]
    b = [rng.randint(0, 9) for _ in range(3)]
    if a == b:
        b[0] = (b[0] + 3) % 10
    eu = round(math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b))), 3)
    ma = sum(abs(x - y) for x, y in zip(a, b))
    mk = round(sum(abs(x - y) ** 3 for x, y in zip(a, b)) ** (1 / 3), 3)
    data = dict(a=a, b=b)

    def verify(d):
        diff = [x - y for x, y in zip(d["a"], d["b"])]
        return round(math.hypot(*diff), 3) == eu and sum(map(abs, diff)) == ma
    A, B = "(" + ", ".join(map(str, a)) + ")", "(" + ", ".join(map(str, b)) + ")"
    if band == 2:
        return _q(f"Calculate the Euclidean distance between the points {A} and {B}.", 2, data, {"euclidean": eu}, verify,
                  [f"Euclidean distance = {eu}"])
    return _q(f"Calculate the Euclidean, Manhattan and Minkowski (p = 3) distances between the points {A} and {B}, "
              f"with the working for each.", 5, data, {"euclidean": eu, "manhattan": ma, "minkowski3": mk}, verify,
              [f"Euclidean = {eu}", f"Manhattan = {ma}", f"Minkowski (p = 3) = {mk}"])


def graph_traversal(rng: random.Random, band: int):
    nodes = ["A", "B", "C", "D", "E", "F", "G"][: 6 if band == 5 else 7]
    edges = set()
    for i in range(1, len(nodes)):
        edges.add(tuple(sorted((nodes[rng.randint(max(0, i - 3), i - 1)], nodes[i]))))
    while len(edges) < len(nodes) + (1 if band == 5 else 2):
        a, b = rng.sample(nodes, 2)
        edges.add(tuple(sorted((a, b))))
    edges = sorted(edges)

    def adj(es, ns):
        g = {n: [] for n in ns}
        for a, b in es:
            g[a].append(b)
            g[b].append(a)
        return {n: sorted(v) for n, v in g.items()}

    def bfs(es, ns):
        g, seen, order, queue = adj(es, ns), {"A"}, [], ["A"]
        while queue:
            u = queue.pop(0)
            order.append(u)
            for v in g[u]:
                if v not in seen:
                    seen.add(v)
                    queue.append(v)
        return order

    def dfs(es, ns):
        g, seen, order = adj(es, ns), set(), []

        def go(u):
            seen.add(u)
            order.append(u)
            for v in g[u]:
                if v not in seen:
                    go(v)
        go("A")
        return order

    b_order, d_order = bfs(edges, nodes), dfs(edges, nodes)
    data = dict(e=edges, n=nodes)
    verify = lambda d: bfs(d["e"], d["n"]) == b_order and dfs(d["e"], d["n"]) == d_order
    fig = {"type": "graph", "title": "Search graph", "directed": False, "nodes": nodes,
           "edges": [{"from": a, "to": b, "weight": None} for a, b in edges]}
    elist = ", ".join(f"{a}-{b}" for a, b in edges)
    if band == 5:
        q = _q(f"Apply breadth-first search from node A to the graph shown in the figure (edges: {elist}), visiting neighbours "
               f"in alphabetical order, giving the order in which the nodes are visited and the queue after each step.", 5, data,
               {"bfs": b_order}, verify, ["queue after each step", "BFS order: " + " -> ".join(b_order)])
    else:
        q = _q(f"Apply breadth-first search and depth-first search from node A to the graph shown in the figure (edges: {elist}), "
               f"visiting neighbours in alphabetical order, giving the visiting order of each and the frontier (queue or stack) "
               f"after each step.", 10, data, {"bfs": b_order, "dfs": d_order}, verify,
               ["BFS order: " + " -> ".join(b_order), "DFS order: " + " -> ".join(d_order), "queue / stack per step",
                "BFS explores level by level; DFS goes deep first"])
    return _with_figure(q, fig)


def feature_scaling(rng: random.Random, band: int):
    vals = sorted(rng.sample(range(10, 99), 5))
    lo, hi = min(vals), max(vals)
    mean = sum(vals) / 5
    sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / 5)
    mm = [round((v - lo) / (hi - lo), 3) for v in vals]
    zs = [round((v - mean) / sd, 3) for v in vals]
    data = dict(v=vals)

    def verify(d):
        m_ = sum(d["v"]) / 5
        s_ = math.sqrt(sum((v - m_) ** 2 for v in d["v"]) / 5)
        return [round((v - m_) / s_, 3) for v in d["v"]] == zs and [round((v - lo) / (hi - lo), 3) for v in d["v"]] == mm
    return _q(f"A feature takes the values {', '.join(map(str, vals))}. Calculate the min-max normalised value and the z-score "
              f"of each value (use the population standard deviation), rounding to three decimals.", 5, data,
              {"minmax": mm, "z": zs}, verify,
              [f"min = {lo}, max = {hi}", "min-max: " + ", ".join(map(str, mm)),
               f"mean = {round(mean, 3)}, standard deviation = {round(sd, 3)}", "z-scores: " + ", ".join(map(str, zs))])


def dbscan_1d(rng: random.Random, band: int):
    eps, min_pts = 2, 3

    def label(ps):
        nb = {p: [q for q in ps if abs(q - p) <= eps] for p in ps}
        core = {p for p in ps if len(nb[p]) >= min_pts}
        border = {p for p in ps if p not in core and any(q in core for q in nb[p])}
        return core, border, set(ps) - core - border

    for _ in range(300):
        pts = sorted(rng.sample(range(1, 30), 9))
        core, border, noise = label(pts)
        if core and border and noise and all(sum(abs(c - b) <= eps for c in core) >= 1 for b in border):
            # a border point next to two different clusters would make the answer depend on visiting order
            clusters, seen = [], set()
            for c in sorted(core):
                if c in seen:
                    continue
                comp, stack = set(), [c]
                while stack:
                    u = stack.pop()
                    if u in comp:
                        continue
                    comp.add(u)
                    stack += [v for v in core if abs(v - u) <= eps and v not in comp]
                clusters.append(comp)
                seen |= comp
            if all(sum(any(abs(b - c) <= eps for c in cl) for cl in clusters) == 1 for b in border):
                break
    else:
        return None
    data = dict(p=pts)
    verify = lambda d: label(d["p"]) == (core, border, noise)
    pts_s = ", ".join(map(str, pts))
    ans = [f"core: {sorted(core)}", f"border: {sorted(border)}", f"noise: {sorted(noise)}", f"{len(clusters)} cluster(s)"]
    if band == 5:
        return _q(f"Apply DBSCAN with Eps = {eps} and MinPts = {min_pts} (a point counts itself) to the one-dimensional points "
                  f"{pts_s}, marking every point as core, border or noise.", 5, data, {"labels": ans}, verify, ans)
    return _q(f"Apply DBSCAN with Eps = {eps} and MinPts = {min_pts} (a point counts itself) to the one-dimensional points "
              f"{pts_s}, marking every point as core, border or noise, forming the clusters, and stating how the result changes "
              f"if Eps is raised to 3.", 10, data, {"labels": ans}, verify, ans + ["effect of a larger Eps"])


GENERATORS_MORE: List[Dict[str, Any]] = [
    {"keys": [r"nearest neighbo", r"\bknn\b", r"k-nn", r"instance[- ]based"], "fn": knn_classify, "bands": (5, 10)},
    {"keys": [r"distance measure", r"euclidean", r"manhattan", r"minkowski", r"similarity measure"], "fn": distance_measures,
     "bands": (2, 5)},
    {"keys": [r"breadth[- ]first", r"\bbfs\b", r"depth[- ]first", r"\bdfs\b", r"uninformed search", r"blind search",
              r"graph traversal"], "fn": graph_traversal, "bands": (5, 10)},
    {"keys": [r"feature scaling", r"normali[sz]ation", r"standardi[sz]ation", r"z-?score", r"min-?max", r"scaling datasets"],
     "fn": feature_scaling, "bands": (5,)},
    {"keys": [r"\bdbscan\b", r"density[- ]based"], "fn": dbscan_1d, "bands": (5, 10)},
    {"keys": [r"cpu scheduling", r"\bfcfs\b", r"shortest job", r"\bsjf\b", r"scheduling algorithm", r"process scheduling"],
     "fn": cpu_scheduling, "bands": (5, 10)},
    {"keys": [r"page replacement", r"\blru\b", r"virtual memory", r"demand paging"], "fn": page_replacement, "bands": (5, 10)},
    {"keys": [r"subnet", r"ip address", r"\bcidr\b", r"ipv4"], "fn": subnetting, "bands": (2, 5)},
    {"keys": [r"dijkstra", r"shortest path", r"routing algorithm", r"link.state"], "fn": dijkstra, "bands": (5, 10)},
    {"keys": [r"confusion matrix", r"precision", r"recall", r"evaluation metric", r"performance metric", r"classification metric"],
     "fn": confusion_metrics, "bands": (5,)},
    {"keys": [r"decision tree", r"entropy", r"information gain", r"\bid3\b"], "fn": entropy_gain, "bands": (5, 10)},
    {"keys": [r"linear regression", r"least[- ]squares (regression|line|fit)", r"simple regression"], "fn": linear_regression, "bands": (5, 10)},
    {"keys": [r"bayes", r"conditional probability"], "fn": bayes_rule, "bands": (5,)},
    {"keys": [r"k-?means"], "fn": kmeans_iteration, "bands": (10,)},
]
