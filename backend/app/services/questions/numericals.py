"""
Numerical question generators. Every question carries its data and the answer
computed in Python, plus an independent `verify` that recomputes the answer from
the data. A generated numerical is rejected if verification fails or the data is
inconsistent (for example a convolution that does not produce an integer size).
"""
from __future__ import annotations

import math
import random
import re
from typing import Callable, Dict, Any, List, Optional


def _q(text, marks_band, data, answer, verify: Callable[[Dict[str, Any]], bool], points, diagram=False):
    return {"question_text": text, "kind": "numerical", "band": marks_band, "data": data, "answer": answer,
            "verify": verify, "answer_points": points, "diagram_required": diagram}


# ----------------------------------------------------------------- deep learning
def conv_output(rng: random.Random, band: int):
    for _ in range(50):
        W = rng.choice([28, 32, 64, 96, 128, 224, 227])
        F = rng.choice([3, 5, 7, 11])
        S = rng.choice([1, 2, 4])
        P = rng.choice(list(range(0, F // 2 + 1)))
        C = rng.choice([1, 3])
        K = rng.choice([16, 32, 64, 96])
        if (W - F + 2 * P) % S == 0 and (W - F + 2 * P) // S + 1 > 0:
            break
    else:
        return None
    out = (W - F + 2 * P) // S + 1
    params = (F * F * C + 1) * K
    data = dict(W=W, F=F, S=S, P=P, C=C, K=K)

    def verify(d):
        num = d["W"] - d["F"] + 2 * d["P"]
        return num % d["S"] == 0 and num // d["S"] + 1 == out and (d["F"] ** 2 * d["C"] + 1) * d["K"] == params

    if band == 2:
        return _q(f"An input of size {W} x {W} is convolved with a {F} x {F} filter using stride {S} and padding {P}. "
                  f"Solve for the spatial size of the output feature map.", 2, data, {"output": out}, verify,
                  [f"(W - F + 2P)/S + 1 = ({W} - {F} + {2 * P})/{S} + 1 = {out}", f"output {out} x {out}"])
    return _q(f"An input image of size {W} x {W} x {C} is passed through a convolution layer with {K} filters of size "
              f"{F} x {F}, stride {S} and padding {P}. Solve for (i) the size of the output volume and (ii) the number "
              f"of learnable parameters in the layer, showing your working.", 5, data,
              {"output": f"{out} x {out} x {K}", "params": params}, verify,
              [f"output side = ({W} - {F} + {2 * P})/{S} + 1 = {out}", f"output volume {out} x {out} x {K}",
               f"parameters = ({F}x{F}x{C} + 1) x {K} = {params}"])


def pooling_output(rng: random.Random, band: int):
    W = rng.choice([24, 28, 32, 56, 112])
    F, S = rng.choice([(2, 2), (3, 2), (2, 1)])
    if (W - F) % S:
        return None
    out = (W - F) // S + 1
    data = dict(W=W, F=F, S=S)
    return _q(f"A feature map of size {W} x {W} x 64 is passed through a max-pooling layer with a {F} x {F} window and "
              f"stride {S}. Solve for the size of the output and the number of learnable parameters in the pooling layer.",
              2, data, {"output": out}, lambda d: (d["W"] - d["F"]) % d["S"] == 0 and (d["W"] - d["F"]) // d["S"] + 1 == out,
              [f"({W} - {F})/{S} + 1 = {out}", f"output {out} x {out} x 64", "zero learnable parameters"])


def gd_update(rng: random.Random, band: int):
    w = rng.choice([0.5, 1.0, 1.5, -0.5])
    x = rng.choice([1.0, 2.0, 3.0])
    y = rng.choice([2.0, 3.0, 4.0])
    eta = rng.choice([0.01, 0.05, 0.1])
    pred = w * x
    grad = 2 * (pred - y) * x
    w1 = w - eta * grad
    pred2 = w1 * x
    grad2 = 2 * (pred2 - y) * x
    w2 = w1 - eta * grad2
    data = dict(w=w, x=x, y=y, eta=eta)

    def verify(d):
        a = d["w"] - d["eta"] * 2 * (d["w"] * d["x"] - d["y"]) * d["x"]
        b = a - d["eta"] * 2 * (a * d["x"] - d["y"]) * d["x"]
        return math.isclose(a, w1, abs_tol=1e-9) and math.isclose(b, w2, abs_tol=1e-9)

    return _q(f"A single-weight model predicts y_hat = w x and is trained with the squared-error loss L = (y_hat - y)^2. "
              f"Apply two iterations of gradient descent with w = {w}, x = {x}, y = {y} and learning rate {eta}, "
              f"reporting the weight and the loss after each iteration.", 5, data,
              {"w1": round(w1, 4), "w2": round(w2, 4)}, verify,
              [f"dL/dw = 2(wx - y)x", f"iteration 1: gradient {grad:.4f}, w = {w1:.4f}, loss = {(w1 * x - y) ** 2:.4f}",
               f"iteration 2: gradient {grad2:.4f}, w = {w2:.4f}, loss = {(w2 * x - y) ** 2:.4f}"])


def neuron_output(rng: random.Random, band: int):
    xs = [rng.choice([1.0, 0.5, -1.0, 2.0]) for _ in range(3)]
    ws = [rng.choice([0.2, -0.4, 0.6, 0.3, -0.1]) for _ in range(3)]
    b = rng.choice([0.1, -0.2, 0.0])
    z = sum(a * c for a, c in zip(xs, ws)) + b
    sig = 1 / (1 + math.exp(-z))
    relu = max(0.0, z)
    tanh = math.tanh(z)
    data = dict(x=xs, w=ws, b=b)

    def verify(d):
        zz = sum(a * c for a, c in zip(d["x"], d["w"])) + d["b"]
        return math.isclose(zz, z, abs_tol=1e-9)

    return _q(f"A neuron receives inputs x = ({', '.join(str(v) for v in xs)}) with weights w = "
              f"({', '.join(str(v) for v in ws)}) and bias b = {b}. Solve for the net input and the neuron output when the "
              f"activation function is (i) sigmoid, (ii) tanh and (iii) ReLU.", 5, data,
              {"z": round(z, 4), "sigmoid": round(sig, 4), "tanh": round(tanh, 4), "relu": round(relu, 4)}, verify,
              [f"z = sum(w x) + b = {z:.4f}", f"sigmoid = {sig:.4f}", f"tanh = {tanh:.4f}", f"ReLU = {relu:.4f}"])


def ce_loss(rng: random.Random, band: int):
    probs = rng.choice([[0.7, 0.2, 0.1], [0.6, 0.3, 0.1], [0.5, 0.25, 0.25], [0.8, 0.15, 0.05]])
    true = rng.choice([0, 1])
    loss = -math.log(probs[true])
    data = dict(p=probs, t=true)
    return _q(f"A softmax classifier outputs the probabilities ({', '.join(str(p) for p in probs)}) for three classes. "
              f"The true class is class {true + 1}. Solve for the categorical cross-entropy loss (natural logarithm), "
              f"noting how the loss would change if the predicted probability of the true class increased.", 2 if band == 2 else 5,
              data, {"loss": round(loss, 4)}, lambda d: math.isclose(-math.log(d["p"][d["t"]]), loss),
              [f"L = -ln({probs[true]}) = {loss:.4f}", "loss decreases as the true-class probability increases"])


# -------------------------------------------------------------- image processing
def hist_eq(rng: random.Random, band: int):
    L = 8
    for _ in range(50):
        counts = [rng.randint(0, 12) for _ in range(L)]
        if sum(counts) and sum(1 for c in counts if c) >= 5:
            break
    n = sum(counts)
    cdf, acc = [], 0
    for c in counts:
        acc += c
        cdf.append(acc / n)
    mapping = [int(round((L - 1) * v)) for v in cdf]
    data = dict(L=L, counts=counts)

    def verify(d):
        nn = sum(d["counts"])
        a, out = 0, []
        for c in d["counts"]:
            a += c
            out.append(int(round((d["L"] - 1) * a / nn)))
        return out == mapping and nn > 0

    table = ", ".join(f"r{k}={c}" for k, c in enumerate(counts))
    return _q(f"A 3-bit image ({n} pixels, grey levels 0 to 7) has the following histogram: {table}. Apply histogram "
              f"equalisation to this image, tabulating the PDF, the CDF, the new grey level for each input level and the "
              f"equalised histogram.", 10 if band == 10 else 5, data, {"mapping": mapping}, verify,
              [f"PDF = n_k/{n}", "CDF accumulated", f"s_k = round(7 x CDF) = {mapping}", "equalised histogram tabulated"])


def mean_median(rng: random.Random, band: int):
    vals = [rng.choice([10, 12, 15, 20, 25, 30, 200, 255, 0]) for _ in range(9)]
    vals[4] = rng.choice([255, 0, 200])
    mean = sum(vals) / 9
    med = sorted(vals)[4]
    grid = f"[{vals[0]} {vals[1]} {vals[2]}; {vals[3]} {vals[4]} {vals[5]}; {vals[6]} {vals[7]} {vals[8]}]"
    data = dict(v=vals)
    return _q(f"Apply (i) a 3 x 3 mean filter and (ii) a 3 x 3 median filter at the centre pixel of the 3 x 3 "
              f"neighbourhood {grid}, noting which result better suppresses the impulse value at the centre.",
              2 if band == 2 else 5, data, {"mean": round(mean, 2), "median": med},
              lambda d: math.isclose(sum(d["v"]) / 9, mean) and sorted(d["v"])[4] == med,
              [f"mean = {sum(vals)}/9 = {mean:.2f}", f"sorted median = {med}", "median removes impulse noise better"])


def storage(rng: random.Random, band: int):
    M = rng.choice([512, 1024, 256, 640])
    N = rng.choice([512, 768, 480, 1024])
    k = rng.choice([1, 8, 24])
    bits = M * N * k
    data = dict(M=M, N=N, k=k)
    return _q(f"Solve for the storage required, in kilobytes, for an uncompressed image of {M} x {N} pixels with "
              f"{k} bit{'s' if k > 1 else ''} per pixel.", 2, data, {"KB": bits / 8 / 1024},
              lambda d: d["M"] * d["N"] * d["k"] == bits,
              [f"bits = {M} x {N} x {k} = {bits}", f"bytes = {bits // 8}", f"KB = {bits / 8 / 1024:.2f}"])


def sobel(rng: random.Random, band: int):
    v = [rng.choice([10, 20, 50, 80, 100, 120]) for _ in range(9)]
    gx = (v[2] + 2 * v[5] + v[8]) - (v[0] + 2 * v[3] + v[6])
    gy = (v[6] + 2 * v[7] + v[8]) - (v[0] + 2 * v[1] + v[2])
    mag = math.hypot(gx, gy)
    grid = f"[{v[0]} {v[1]} {v[2]}; {v[3]} {v[4]} {v[5]}; {v[6]} {v[7]} {v[8]}]"
    data = dict(v=v)

    def verify(d):
        a = d["v"]
        return (a[2] + 2 * a[5] + a[8]) - (a[0] + 2 * a[3] + a[6]) == gx and (a[6] + 2 * a[7] + a[8]) - (a[0] + 2 * a[1] + a[2]) == gy

    return _q(f"Apply the Sobel operators to the 3 x 3 neighbourhood {grid} to obtain Gx, Gy, the gradient magnitude "
              f"and the gradient direction at the centre pixel.", 5, data,
              {"Gx": gx, "Gy": gy, "magnitude": round(mag, 2)}, verify,
              [f"Gx = {gx}", f"Gy = {gy}", f"|G| = sqrt(Gx^2 + Gy^2) = {mag:.2f}",
               f"direction = atan2(Gy, Gx) = {math.degrees(math.atan2(gy, gx)):.1f} degrees"])


def compression_ratio(rng: random.Random, band: int):
    M = rng.choice([256, 512])
    k = 8
    comp = rng.choice([16384, 32768, 8192, 24576])
    orig = M * M * k // 8
    cr = orig / comp
    rd = 1 - 1 / cr
    data = dict(M=M, k=k, comp=comp)
    return _q(f"A {M} x {M} image with {k} bits per pixel is compressed to {comp} bytes. Solve for the compression ratio "
              f"and the relative data redundancy.", 2, data, {"CR": round(cr, 2), "RD": round(rd, 3)},
              lambda d: math.isclose(d["M"] * d["M"] * d["k"] / 8 / d["comp"], cr),
              [f"original = {orig} bytes", f"C = {orig}/{comp} = {cr:.2f}", f"R_D = 1 - 1/C = {rd:.3f}"])




def cnn_pipeline(rng: random.Random, band: int):
    W = rng.choice([32, 64, 28])
    C = 3 if W != 28 else 1
    k1, k2 = rng.choice([(16, 32), (32, 64), (8, 16)])
    # conv 3x3 pad 1 stride 1 keeps size; pool 2x2 stride 2 halves it
    s1 = W
    p1 = s1 // 2
    s2 = p1
    p2 = s2 // 2
    fc_in = p2 * p2 * k2
    n_cls = rng.choice([10, 5])
    params = (3 * 3 * C + 1) * k1 + (3 * 3 * k1 + 1) * k2 + (fc_in + 1) * n_cls
    data = dict(W=W, C=C, k1=k1, k2=k2, n=n_cls)

    def verify(d):
        q1 = d["W"] // 2
        q2 = q1 // 2
        return d["W"] % 4 == 0 and (3 * 3 * d["C"] + 1) * d["k1"] + (3 * 3 * d["k1"] + 1) * d["k2"] + (q2 * q2 * d["k2"] + 1) * d["n"] == params

    return _q(f"A CNN takes a {W} x {W} x {C} input and applies: Conv1 with {k1} filters of 3 x 3 (stride 1, padding 1), "
              f"ReLU, 2 x 2 max pooling (stride 2), Conv2 with {k2} filters of 3 x 3 (stride 1, padding 1), ReLU, 2 x 2 max "
              f"pooling (stride 2), then a fully connected layer with {n_cls} outputs. Solve for the output shape after "
              f"every layer and the number of learnable parameters in each layer and in total.",
              10, data, {"params": params}, verify,
              [f"Conv1 {s1}x{s1}x{k1}", f"Pool1 {p1}x{p1}x{k1}", f"Conv2 {s2}x{s2}x{k2}", f"Pool2 {p2}x{p2}x{k2}",
               f"flatten {fc_in}", f"total parameters {params}"])


def gd_momentum(rng: random.Random, band: int):
    w = rng.choice([2.0, 3.0, -2.0])
    eta = rng.choice([0.1, 0.2])
    beta = 0.9
    # loss L = w^2, gradient 2w
    v, ws = 0.0, []
    cur = w
    for _ in range(3):
        g = 2 * cur
        v = beta * v + g
        cur = cur - eta * v
        ws.append(round(cur, 4))
    data = dict(w=w, eta=eta, beta=beta)

    def verify(d):
        vv, c, out = 0.0, d["w"], []
        for _ in range(3):
            vv = d["beta"] * vv + 2 * c
            c = c - d["eta"] * vv
            out.append(round(c, 4))
        return out == ws

    return _q(f"The loss L(w) = w^2 is to be minimised from w = {w} by gradient descent with momentum (learning rate {eta}, "
              f"momentum coefficient {beta}, initial velocity 0). Apply three iterations of this update, tabulating the "
              f"gradient, velocity and weight at each step and the progress towards the minimum.", 10, data, {"w_after_3": ws}, verify,
              ["v = beta v + dL/dw, w = w - eta v", f"weights after each iteration: {ws}", "comparison with plain gradient descent"])


def median_filter_grid(rng: random.Random, band: int):
    g = [[rng.choice([10, 12, 14, 15, 16, 18, 20]) for _ in range(5)] for _ in range(5)]
    for _ in range(3):
        g[rng.randint(1, 3)][rng.randint(1, 3)] = rng.choice([0, 255])
    out = [[sorted(g[r + i][c + j] for i in (-1, 0, 1) for j in (-1, 0, 1))[4] for c in (1, 2, 3)] for r in (1, 2, 3)]
    data = dict(g=g)

    def verify(d):
        gg = d["g"]
        return [[sorted(gg[r + i][c + j] for i in (-1, 0, 1) for j in (-1, 0, 1))[4] for c in (1, 2, 3)] for r in (1, 2, 3)] == out

    rows = "; ".join(" ".join(str(x) for x in row) for row in g)
    return _q(f"The 5 x 5 image region below contains salt-and-pepper noise: [{rows}]. Apply a 3 x 3 median filter to "
              f"the nine interior pixels, writing out the filtered 3 x 3 result and the 3 x 3 mean filter output at the "
              f"centre pixel for comparison.",
              10, data, {"median": out}, verify, [f"median outputs {out}", "mean at centre", "median rejects impulses"])


def otsu_threshold(rng: random.Random, band: int):
    counts = [rng.randint(2, 12) for _ in range(8)]
    counts[rng.choice([0, 1])] += 10
    counts[rng.choice([6, 7])] += 10
    n = sum(counts)
    p = [c / n for c in counts]
    mg = sum(i * pi for i, pi in enumerate(p))
    best, best_k = -1.0, 0
    for k in range(7):
        w0 = sum(p[:k + 1])
        if w0 in (0, 1):
            continue
        m0 = sum(i * p[i] for i in range(k + 1))
        var = (mg * w0 - m0) ** 2 / (w0 * (1 - w0))
        if var > best + 1e-12:
            best, best_k = var, k
    data = dict(counts=counts)

    def verify(d):
        nn = sum(d["counts"])
        pp = [c / nn for c in d["counts"]]
        m = sum(i * x for i, x in enumerate(pp))
        bb, bk = -1.0, 0
        for k in range(7):
            w0 = sum(pp[:k + 1])
            if w0 in (0, 1):
                continue
            m0 = sum(i * pp[i] for i in range(k + 1))
            var = (m * w0 - m0) ** 2 / (w0 * (1 - w0))
            if var > bb + 1e-12:
                bb, bk = var, k
        return bk == best_k

    table = ", ".join(f"r{k}={c}" for k, c in enumerate(counts))
    return _q(f"A 3-bit image has the histogram {table}. Apply Otsu's method to this histogram, tabulating "
              f"the between-class variance for each candidate threshold k = 0 to 6 and the optimum threshold it gives, "
              f"with the class into which grey level {best_k + 1} falls.", 10, data, {"threshold": best_k},
              verify, ["class probabilities and means", "sigma_B^2(k) = (mG w0 - m0)^2 / (w0 (1 - w0))", f"optimum k = {best_k}"])


def batchnorm(rng: random.Random, band: int):
    xs = rng.choice([[2.0, 4.0, 6.0, 8.0], [1.0, 3.0, 5.0, 7.0], [4.0, 6.0, 10.0, 12.0]])
    gamma, beta = rng.choice([(1.0, 0.0), (2.0, 0.5), (0.5, 1.0)])
    mu = sum(xs) / 4
    var = sum((x - mu) ** 2 for x in xs) / 4
    ys = [round(gamma * (x - mu) / math.sqrt(var + 1e-5) + beta, 3) for x in xs]
    data = dict(x=xs, g=gamma, b=beta)

    def verify(d):
        m = sum(d["x"]) / 4
        v = sum((x - m) ** 2 for x in d["x"]) / 4
        return [round(d["g"] * (x - m) / math.sqrt(v + 1e-5) + d["b"], 3) for x in d["x"]] == ys

    return _q(f"A mini-batch of four activations for one neuron is ({', '.join(str(x) for x in xs)}). Apply batch "
              f"normalisation with gamma = {gamma}, beta = {beta} and epsilon = 0.00001, showing the batch mean, the batch "
              f"variance and the four normalised outputs.", 5, data, {"y": ys}, verify,
              [f"mean = {mu}", f"variance = {var}", f"outputs = {ys}"])


def rnn_steps(rng: random.Random, band: int):
    wx = rng.choice([0.5, 1.0, 0.8])
    wh = rng.choice([0.5, -0.5, 0.3])
    b = rng.choice([0.0, 0.1])
    xs = rng.choice([[1.0, 0.5, -1.0], [0.5, 1.0, 0.0], [1.0, -1.0, 2.0]])
    h, hs = 0.0, []
    for x in xs:
        h = math.tanh(wx * x + wh * h + b)
        hs.append(round(h, 4))
    data = dict(wx=wx, wh=wh, b=b, x=xs)

    def verify(d):
        hh, out = 0.0, []
        for x in d["x"]:
            hh = math.tanh(d["wx"] * x + d["wh"] * hh + d["b"])
            out.append(round(hh, 4))
        return out == hs

    return _q(f"A single-unit RNN uses h_t = tanh(w_x x_t + w_h h_(t-1) + b) with w_x = {wx}, w_h = {wh}, b = {b} and "
              f"h_0 = 0. Solve for the hidden state at each of the three time steps for the input sequence "
              f"x = ({', '.join(str(x) for x in xs)}).", 5, data, {"h": hs}, verify, [f"h1, h2, h3 = {hs}"])


def rotate_point(rng: random.Random, band: int):
    x, y = rng.choice([(10, 0), (4, 3), (6, 8), (5, 5)])
    th = rng.choice([30, 45, 60, 90])
    tx, ty = rng.choice([(2, 3), (5, -1), (0, 4)])
    r = math.radians(th)
    xr, yr = x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r)
    xf, yf = round(xr + tx, 3), round(yr + ty, 3)
    data = dict(x=x, y=y, th=th, tx=tx, ty=ty)

    def verify(d):
        rr = math.radians(d["th"])
        return (round(d["x"] * math.cos(rr) - d["y"] * math.sin(rr) + d["tx"], 3),
                round(d["x"] * math.sin(rr) + d["y"] * math.cos(rr) + d["ty"], 3)) == (xf, yf)

    return _q(f"A pixel at ({x}, {y}) is rotated anticlockwise by {th} degrees about the origin and then translated by "
              f"({tx}, {ty}). Use homogeneous coordinates to obtain the composite transformation matrix and the new "
              f"position of the pixel.", 5, data, {"new": (xf, yf)}, verify,
              ["rotation and translation matrices", "composite T x R", f"new position ({xf}, {yf})"])


def glcm(rng: random.Random, band: int):
    img = [[rng.randint(0, 3) for _ in range(4)] for _ in range(4)]
    m = [[0] * 4 for _ in range(4)]
    for r in range(4):
        for c in range(3):
            m[img[r][c]][img[r][c + 1]] += 1
    tot = sum(map(sum, m))
    contrast = round(sum((i - j) ** 2 * m[i][j] for i in range(4) for j in range(4)) / tot, 4)
    data = dict(img=img)

    def verify(d):
        mm = [[0] * 4 for _ in range(4)]
        for r in range(4):
            for c in range(3):
                mm[d["img"][r][c]][d["img"][r][c + 1]] += 1
        return mm == m and round(sum((i - j) ** 2 * mm[i][j] for i in range(4) for j in range(4)) / sum(map(sum, mm)), 4) == contrast

    rows = "; ".join(" ".join(str(v) for v in row) for row in img)
    return _q(f"Calculate the grey-level co-occurrence matrix of the 4 x 4 image [{rows}] (grey levels 0 to 3) "
              f"for the offset (0, 1), that is, each pixel and its right-hand neighbour, together with its normalised form "
              f"and its contrast feature.", 10, data, {"glcm": m, "contrast": contrast}, verify,
              [f"GLCM = {m}", f"total pairs = {tot}", f"contrast = {contrast}"])


def iou(rng: random.Random, band: int):
    a = rng.choice([(10, 10, 50, 50), (0, 0, 40, 30), (20, 20, 60, 80)])
    dx, dy = rng.choice([(10, 10), (20, 5), (15, 15)])
    b = (a[0] + dx, a[1] + dy, a[2] + dx, a[3] + dy)
    iw = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    ih = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = iw * ih
    area = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    val = round(inter / (area(a) + area(b) - inter), 4)
    data = dict(a=a, b=b)

    def verify(d):
        A, B = d["a"], d["b"]
        w = max(0, min(A[2], B[2]) - max(A[0], B[0]))
        h = max(0, min(A[3], B[3]) - max(A[1], B[1]))
        return round(w * h / (area(A) + area(B) - w * h), 4) == val

    return _q(f"A ground-truth box has corners (x1, y1, x2, y2) = {a} and a predicted box has corners {b}. Solve for the "
              f"Intersection over Union, noting whether the detection counts as correct at an IoU threshold of 0.5.",
              5 if band == 5 else 2, data, {"iou": val}, verify,
              [f"intersection = {inter}", f"union = {area(a) + area(b) - inter}", f"IoU = {val}", "correct if IoU >= 0.5"])


def adam_steps(rng: random.Random, band: int):
    w = rng.choice([1.0, 0.5, 2.0])
    grads = rng.choice([[0.2, 0.1], [0.4, -0.2], [0.1, 0.3]])
    eta, b1, b2, eps = 0.1, 0.9, 0.999, 1e-8
    m = v = 0.0
    ws = []
    cur = w
    for t, g in enumerate(grads, 1):
        m = b1 * m + (1 - b1) * g
        v = b2 * v + (1 - b2) * g * g
        mh, vh = m / (1 - b1 ** t), v / (1 - b2 ** t)
        cur = cur - eta * mh / (math.sqrt(vh) + eps)
        ws.append(round(cur, 4))
    data = dict(w=w, g=grads)

    def verify(d):
        mm = vv = 0.0
        c = d["w"]
        out = []
        for t, g in enumerate(d["g"], 1):
            mm = b1 * mm + (1 - b1) * g
            vv = b2 * vv + (1 - b2) * g * g
            c = c - eta * (mm / (1 - b1 ** t)) / (math.sqrt(vv / (1 - b2 ** t)) + eps)
            out.append(round(c, 4))
        return out == ws

    return _q(f"A parameter w = {w} is updated with the Adam optimiser (learning rate 0.1, beta1 = 0.9, beta2 = 0.999, "
              f"epsilon = 1e-8). The gradients at the first two steps are {grads[0]} and {grads[1]}. Apply both Adam updates, showing m, v, "
              f"the bias-corrected estimates and the updated weight at each step.", 10, data, {"w": ws}, verify,
              ["m and v updates", "bias correction", f"weights after steps: {ws}", "m_hat/sqrt(v_hat) is about 1 at t = 1"])


def backprop_step(rng: random.Random, band: int):
    x, t = rng.choice([(1.0, 1.0), (0.5, 0.0), (1.0, 0.0)])
    w1, w2 = rng.choice([(0.5, 0.4), (0.3, -0.6), (0.8, 0.2)])
    eta = 0.5
    sg = lambda z: 1 / (1 + math.exp(-z))
    h = sg(w1 * x)
    y = sg(w2 * h)
    d_out = (y - t) * y * (1 - y)
    d_hid = d_out * w2 * h * (1 - h)
    n2 = round(w2 - eta * d_out * h, 4)
    n1 = round(w1 - eta * d_hid * x, 4)
    data = dict(x=x, t=t, w1=w1, w2=w2)

    def verify(d):
        hh = sg(d["w1"] * d["x"])
        yy = sg(d["w2"] * hh)
        do = (yy - d["t"]) * yy * (1 - yy)
        dh = do * d["w2"] * hh * (1 - hh)
        return (round(d["w2"] - eta * do * hh, 4), round(d["w1"] - eta * dh * d["x"], 4)) == (n2, n1)

    return _q(f"A network has one input x, one hidden neuron and one output neuron, both with sigmoid activation and no "
              f"bias. The weights are w1 = {w1} (input to hidden) and w2 = {w2} (hidden to output). Apply one forward pass and one "
              f"backpropagation step for x = {x}, target t = {t}, squared-error loss E = 0.5 (t - y)^2 and learning rate 0.5, "
              f"showing the error terms and the updated weights.", 10, data,
              {"w1": n1, "w2": n2}, verify,
              [f"h = {h:.4f}, y = {y:.4f}", f"delta_out = {d_out:.4f}", f"delta_hidden = {d_hid:.4f}", f"w2' = {n2}, w1' = {n1}"])


GENERATORS: List[Dict[str, Any]] = [
    {"keys": [r"convolution", r"\bcnn", r"stride", r"padding", r"\bfilters?\b"], "fn": conv_output, "bands": (2, 5)},
    {"keys": [r"pooling"], "fn": pooling_output, "bands": (2,)},
    {"keys": [r"gradient descent", r"\bsgd\b"], "fn": gd_update, "bands": (5,)},
    {"keys": [r"activation function", r"perceptron", r"artificial neur", r"sigmoid"], "fn": neuron_output, "bands": (5,)},
    {"keys": [r"loss function", r"cross-?entropy"], "fn": ce_loss, "bands": (2, 5)},
    {"keys": [r"histogram"], "fn": hist_eq, "bands": (5, 10)},
    {"keys": [r"smoothing", r"median", r"noise", r"filtering technique", r"spatial filter"], "fn": mean_median, "bands": (2, 5)},
    {"keys": [r"sampling", r"quanti[sz]ation", r"resolution", r"pixel"], "fn": storage, "bands": (2,)},
    {"keys": [r"edge detection", r"sobel"], "fn": sobel, "bands": (5,)},
    {"keys": [r"compression"], "fn": compression_ratio, "bands": (2,)},
    {"keys": [r"convolutional neural", r"\bcnns?\b", r"pooling"], "fn": cnn_pipeline, "bands": (10,)},
    {"keys": [r"gradient descent", r"momentum"], "fn": gd_momentum, "bands": (10,)},
    {"keys": [r"smoothing", r"median", r"filtering technique", r"noise"], "fn": median_filter_grid, "bands": (10,)},
    {"keys": [r"threshold", r"\botsu"], "fn": otsu_threshold, "bands": (10,)},
    {"keys": [r"batch normali[sz]ation"], "fn": batchnorm, "bands": (5,)},
    {"keys": [r"\badam\b", r"optimi[sz]er"], "fn": adam_steps, "bands": (10,)},
    {"keys": [r"backpropagation"], "fn": backprop_step, "bands": (10,)},
    {"keys": [r"recurrent", r"\brnn"], "fn": rnn_steps, "bands": (5,)},
    {"keys": [r"geometric transformation", r"rotation"], "fn": rotate_point, "bands": (5,)},
    {"keys": [r"texture analysis", r"glcm"], "fn": glcm, "bands": (10,)},
    {"keys": [r"object detection", r"\byolo"], "fn": iou, "bands": (2, 5)},
]


def _grid(rows, title):
    return {"type": "table", "title": title, "columns": [], "rows": [[str(v) for v in r] for r in rows]}


def auto_figure(family: str, q: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Figure spec built from the question's OWN data (never contradicts the text)."""
    d = q.get("data") or {}
    try:
        if family in ("hist_eq", "otsu_threshold"):
            return {"type": "bar", "title": "Histogram of the given image", "labels": [f"r{k}" for k in range(len(d["counts"]))],
                    "values": d["counts"], "y_label": "Number of pixels"}
        if family == "median_filter_grid":
            return _grid(d["g"], "5 x 5 image region (grey levels)")
        if family == "glcm":
            return _grid(d["img"], "4 x 4 image (grey levels 0-3)")
        if family in ("sobel", "mean_median"):
            v = d["v"]
            return _grid([v[0:3], v[3:6], v[6:9]], "3 x 3 neighbourhood")
        if family == "cnn_pipeline":
            W, C = d["W"], d["C"]
            return {"type": "flow", "title": "CNN architecture",
                    "steps": [f"Input {W}x{W}x{C}", f"Conv1 3x3, {d['k1']} filters", "ReLU", "MaxPool 2x2",
                              f"Conv2 3x3, {d['k2']} filters", "ReLU", "MaxPool 2x2", f"FC {d['n']} outputs"]}
        if family == "backprop_step":
            return {"type": "graph", "title": "Network (sigmoid units, no bias)", "directed": True, "nodes": ["x", "h", "y"],
                    "edges": [{"from": "x", "to": "h", "weight": d["w1"]}, {"from": "h", "to": "y", "weight": d["w2"]}]}
        if family == "neuron_output":
            nodes = [f"x{i + 1}={x}" for i, x in enumerate(d["x"])] + ["Neuron"]
            return {"type": "graph", "title": f"Neuron with bias b = {d['b']}", "directed": True, "nodes": nodes,
                    "edges": [{"from": nodes[i], "to": "Neuron", "weight": w} for i, w in enumerate(d["w"])]}
        if family == "rnn_steps":
            return {"type": "flow", "title": "RNN unrolled over three time steps",
                    "steps": ["h0 = 0", f"x1 = {d['x'][0]} -> h1", f"x2 = {d['x'][1]} -> h2", f"x3 = {d['x'][2]} -> h3"]}
        if family == "iou":
            a, b = d["a"], d["b"]
            return {"type": "table", "title": "Bounding boxes (x1, y1, x2, y2)", "columns": ["Box", "x1", "y1", "x2", "y2"],
                    "rows": [["Ground truth", *a], ["Predicted", *b]]}
    except Exception:
        return None
    return None


def numericals_for(topic_text: str, band: int, rng: random.Random) -> List[Dict[str, Any]]:
    from .numericals_more import GENERATORS_MORE   # imported here: that module reuses _q from this one
    out = []
    low = topic_text.lower()
    for g in GENERATORS + GENERATORS_MORE:
        if band in g["bands"] and any(re.search(k, low) for k in g["keys"]):
            q = g["fn"](rng, band)
            if q is not None:
                q["family"] = g["fn"].__name__   # same problem type with different numbers = same family
                if band >= 5 and not q.get("figure"):
                    fig = auto_figure(q["family"], q)
                    if fig:
                        q["figure"] = fig
                        q["diagram_required"] = True
                        if "figure" not in q["question_text"].lower():
                            q["question_text"] = q["question_text"].rstrip() + " (The given data are shown in the figure.)"
                out.append(q)
    return out


def verify_numerical(q: Dict[str, Any]) -> bool:
    try:
        return bool(q["verify"](q["data"]))
    except Exception:
        return False
