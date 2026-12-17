"""
SmartQP Multi-Domain Vector Diagram Generator.

Generates clean, scalable, publication-quality vector SVG diagrams
for examination question papers across ALL academic engineering & science domains:
1. Algorithms & Flowcharts (Flowchart, Process Control Flow)
2. Data Structures & Graph Theory (Binary Search Trees, Weighted Graphs)
3. Digital Logic & Computer Systems (Logic Gates, Half/Full Adders)
4. Database Systems (Entity-Relationship ER Diagrams, Relational Models)
5. Software Engineering & Systems (3-Tier Architecture, Client-Server)
6. Theory of Computation & Automata (Finite State Machines, DFA/NFA)
7. Mathematics & Engineering Plots (Coordinate Axes, Curves, Distributions)
8. Neural Networks & Deep Learning (Adam Optimizer, Backpropagation, CNN, Perceptron, MLP)

All diagrams are pure vector SVG, render natively in HTML, export cleanly to PDF/DOCX,
and can be customized or added at will by faculty.
"""
import re
from typing import Dict, Any, Optional, Tuple


def _escape(text: str) -> str:
    """Escape XML special characters."""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


# ==============================================================================
# 1. ALGORITHMS & FLOWCHARTS
# ==============================================================================
def generate_flowchart_diagram(
    title: str = "Algorithm Control Flowchart",
    condition: str = "Is N &gt; 1?",
    process_yes: str = "Sum = Sum + N; N = N - 1",
    process_no: str = "Return Sum",
    caption: str = "Figure: Algorithmic Decision & Iteration Control Flow"
) -> str:
    """Generates an algorithmic decision flowchart SVG."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 740 240" width="100%" height="240" class="smartqp-diagram smartqp-flowchart">
  <defs>
    <filter id="fcShadow" x="-5%" y="-5%" width="110%" height="115%">
      <feDropShadow dx="0" dy="2" stdDeviation="2" flood-opacity="0.08" />
    </filter>
    <marker id="fcArrow" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 8 5 L 0 9 z" fill="#475569" />
    </marker>
  </defs>

  <rect width="740" height="240" rx="12" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="28" font-family="system-ui, -apple-system, sans-serif" font-size="12" font-weight="700" fill="#1e293b">{_escape(title)}</text>

  <!-- Node 1: Start (Pill) -->
  <g transform="translate(30, 85)" filter="url(#fcShadow)">
    <rect width="90" height="42" rx="21" fill="#4f46e5" />
    <text x="45" y="26" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">START</text>
  </g>

  <!-- Arrow Start -> Input -->
  <line x1="120" y1="106" x2="160" y2="106" stroke="#475569" stroke-width="2" marker-end="url(#fcArrow)" />

  <!-- Node 2: Input N (Parallelogram) -->
  <g transform="translate(160, 85)" filter="url(#fcShadow)">
    <polygon points="12,0 120,0 108,42 0,42" fill="#0284c7" />
    <text x="60" y="26" font-family="system-ui, sans-serif" font-size="11" font-weight="600" fill="#ffffff" text-anchor="middle">Input (N)</text>
  </g>

  <!-- Arrow Input -> Decision -->
  <line x1="280" y1="106" x2="320" y2="106" stroke="#475569" stroke-width="2" marker-end="url(#fcArrow)" />

  <!-- Node 3: Decision Diamond -->
  <g transform="translate(320, 71)" filter="url(#fcShadow)">
    <polygon points="65,0 130,35 65,70 0,35" fill="#d97706" />
    <text x="65" y="39" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">{condition}</text>
  </g>

  <!-- Branch YES (Down to Process) -->
  <path d="M 385 141 L 385 180 L 460 180" fill="none" stroke="#475569" stroke-width="2" marker-end="url(#fcArrow)" />
  <text x="395" y="160" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#059669">YES</text>

  <!-- Node 4: Process Box (YES) -->
  <g transform="translate(460, 158)" filter="url(#fcShadow)">
    <rect width="160" height="44" rx="6" fill="#059669" />
    <text x="80" y="27" font-family="system-ui, sans-serif" font-size="10" font-weight="600" fill="#ffffff" text-anchor="middle">{process_yes}</text>
  </g>

  <!-- Loop back from Process to Decision -->
  <path d="M 620 180 L 645 180 L 645 50 L 385 50 L 385 71" fill="none" stroke="#64748b" stroke-width="1.5" stroke-dasharray="3,3" marker-end="url(#fcArrow)" />

  <!-- Branch NO (Right to End) -->
  <line x1="450" y1="106" x2="500" y2="106" stroke="#475569" stroke-width="2" marker-end="url(#fcArrow)" />
  <text x="465" y="98" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#dc2626">NO</text>

  <!-- Node 5: Output / End -->
  <g transform="translate(500, 85)" filter="url(#fcShadow)">
    <rect width="110" height="42" rx="8" fill="#475569" />
    <text x="55" y="26" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">{process_no}</text>
  </g>

  <line x1="610" y1="106" x2="640" y2="106" stroke="#475569" stroke-width="2" marker-end="url(#fcArrow)" />

  <g transform="translate(640, 85)" filter="url(#fcShadow)">
    <rect width="70" height="42" rx="21" fill="#dc2626" />
    <text x="35" y="26" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">STOP</text>
  </g>

  <!-- Caption Footer -->
  <text x="370" y="228" font-family="system-ui, sans-serif" font-size="11" font-style="italic" fill="#64748b" text-anchor="middle">{_escape(caption)}</text>
</svg>"""


# ==============================================================================
# 2. DATA STRUCTURES: BINARY SEARCH TREE (BST)
# ==============================================================================
def generate_tree_diagram(
    root: str = "50",
    left: str = "30",
    right: str = "70",
    ll: str = "20",
    lr: str = "40",
    rl: str = "60",
    rr: str = "80",
    caption: str = "Figure: Binary Search Tree (BST) Node Hierarchy"
) -> str:
    """Generates a balanced Binary Search Tree vector diagram."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 250" width="100%" height="250" class="smartqp-diagram smartqp-bst">
  <defs>
    <filter id="bstShadow" x="-10%" y="-10%" width="120%" height="120%">
      <feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-opacity="0.12" />
    </filter>
  </defs>

  <rect width="680" height="250" rx="12" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="26" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#1e293b">Binary Search Tree Structure</text>

  <!-- Connectors Level 0 to 1 -->
  <line x1="340" y1="65" x2="200" y2="125" stroke="#94a3b8" stroke-width="2.5" />
  <line x1="340" y1="65" x2="480" y2="125" stroke="#94a3b8" stroke-width="2.5" />

  <!-- Connectors Level 1 to 2 -->
  <line x1="200" y1="125" x2="130" y2="185" stroke="#94a3b8" stroke-width="2" />
  <line x1="200" y1="125" x2="270" y2="185" stroke="#94a3b8" stroke-width="2" />
  <line x1="480" y1="125" x2="410" y2="185" stroke="#94a3b8" stroke-width="2" />
  <line x1="480" y1="125" x2="550" y2="185" stroke="#94a3b8" stroke-width="2" />

  <!-- Root Node (Level 0) -->
  <g transform="translate(340, 65)" filter="url(#bstShadow)">
    <circle r="22" fill="#4f46e5" stroke="#ffffff" stroke-width="2" />
    <text y="5" font-family="system-ui, sans-serif" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle">{root}</text>
  </g>

  <!-- Level 1 Nodes -->
  <g transform="translate(200, 125)" filter="url(#bstShadow)">
    <circle r="19" fill="#0284c7" stroke="#ffffff" stroke-width="2" />
    <text y="5" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">{left}</text>
  </g>
  <g transform="translate(480, 125)" filter="url(#bstShadow)">
    <circle r="19" fill="#0284c7" stroke="#ffffff" stroke-width="2" />
    <text y="5" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">{right}</text>
  </g>

  <!-- Level 2 Nodes (Leaves) -->
  <g transform="translate(130, 185)" filter="url(#bstShadow)">
    <circle r="16" fill="#059669" stroke="#ffffff" stroke-width="2" />
    <text y="4" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">{ll}</text>
  </g>
  <g transform="translate(270, 185)" filter="url(#bstShadow)">
    <circle r="16" fill="#059669" stroke="#ffffff" stroke-width="2" />
    <text y="4" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">{lr}</text>
  </g>
  <g transform="translate(410, 185)" filter="url(#bstShadow)">
    <circle r="16" fill="#059669" stroke="#ffffff" stroke-width="2" />
    <text y="4" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">{rl}</text>
  </g>
  <g transform="translate(550, 185)" filter="url(#bstShadow)">
    <circle r="16" fill="#059669" stroke="#ffffff" stroke-width="2" />
    <text y="4" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">{rr}</text>
  </g>

  <!-- Footer Caption -->
  <text x="340" y="235" font-family="system-ui, sans-serif" font-size="11" font-style="italic" fill="#64748b" text-anchor="middle">{_escape(caption)}</text>
</svg>"""


# ==============================================================================
# 3. GRAPH THEORY & COMPUTER NETWORKS: WEIGHTED GRAPH
# ==============================================================================
def generate_graph_diagram(
    caption: str = "Figure: Weighted Directed Graph Topology"
) -> str:
    """Generates a weighted network graph diagram."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 240" width="100%" height="240" class="smartqp-diagram smartqp-graph">
  <defs>
    <filter id="gShadow" x="-10%" y="-10%" width="120%" height="120%">
      <feDropShadow dx="0" dy="2" stdDeviation="2" flood-opacity="0.1" />
    </filter>
    <marker id="gArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 8 5 L 0 9 z" fill="#64748b" />
    </marker>
  </defs>

  <rect width="680" height="240" rx="12" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="26" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#1e293b">Network Graph &amp; Edge Weights</text>

  <!-- Edges -->
  <!-- A(90, 110) -> B(230, 60) -->
  <line x1="108" y1="102" x2="212" y2="68" stroke="#64748b" stroke-width="2" marker-end="url(#gArrow)" />
  <rect x="150" y="72" width="22" height="16" rx="4" fill="#f1f5f9" stroke="#cbd5e1" />
  <text x="161" y="84" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#475569" text-anchor="middle">4</text>

  <!-- A(90, 110) -> C(230, 160) -->
  <line x1="108" y1="118" x2="212" y2="152" stroke="#64748b" stroke-width="2" marker-end="url(#gArrow)" />
  <rect x="150" y="126" width="22" height="16" rx="4" fill="#f1f5f9" stroke="#cbd5e1" />
  <text x="161" y="138" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#475569" text-anchor="middle">2</text>

  <!-- B(230, 60) -> C(230, 160) -->
  <line x1="230" y1="80" x2="230" y2="140" stroke="#64748b" stroke-width="2" marker-end="url(#gArrow)" />
  <rect x="236" y="102" width="22" height="16" rx="4" fill="#f1f5f9" stroke="#cbd5e1" />
  <text x="247" y="114" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#475569" text-anchor="middle">1</text>

  <!-- B(230, 60) -> D(430, 60) -->
  <line x1="250" y1="60" x2="410" y2="60" stroke="#64748b" stroke-width="2" marker-end="url(#gArrow)" />
  <rect x="320" y="48" width="22" height="16" rx="4" fill="#f1f5f9" stroke="#cbd5e1" />
  <text x="331" y="60" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#475569" text-anchor="middle">5</text>

  <!-- C(230, 160) -> D(430, 60) -->
  <line x1="248" y1="151" x2="412" y2="69" stroke="#64748b" stroke-width="2" marker-end="url(#gArrow)" />
  <rect x="320" y="104" width="22" height="16" rx="4" fill="#f1f5f9" stroke="#cbd5e1" />
  <text x="331" y="116" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#475569" text-anchor="middle">8</text>

  <!-- C(230, 160) -> E(430, 160) -->
  <line x1="250" y1="160" x2="410" y2="160" stroke="#64748b" stroke-width="2" marker-end="url(#gArrow)" />
  <rect x="320" y="148" width="22" height="16" rx="4" fill="#f1f5f9" stroke="#cbd5e1" />
  <text x="331" y="160" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#475569" text-anchor="middle">10</text>

  <!-- D(430, 60) -> E(430, 160) -->
  <line x1="430" y1="80" x2="430" y2="140" stroke="#64748b" stroke-width="2" marker-end="url(#gArrow)" />
  <rect x="436" y="102" width="22" height="16" rx="4" fill="#f1f5f9" stroke="#cbd5e1" />
  <text x="447" y="114" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#475569" text-anchor="middle">2</text>

  <!-- D(430, 60) -> Z(580, 110) -->
  <line x1="448" y1="68" x2="562" y2="102" stroke="#64748b" stroke-width="2" marker-end="url(#gArrow)" />
  <rect x="495" y="74" width="22" height="16" rx="4" fill="#f1f5f9" stroke="#cbd5e1" />
  <text x="506" y="86" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#475569" text-anchor="middle">6</text>

  <!-- E(430, 160) -> Z(580, 110) -->
  <line x1="448" y1="152" x2="562" y2="118" stroke="#64748b" stroke-width="2" marker-end="url(#gArrow)" />
  <rect x="495" y="126" width="22" height="16" rx="4" fill="#f1f5f9" stroke="#cbd5e1" />
  <text x="506" y="138" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#475569" text-anchor="middle">3</text>

  <!-- Node Vertices -->
  <g transform="translate(90, 110)" filter="url(#gShadow)"><circle r="20" fill="#4f46e5" stroke="#ffffff" stroke-width="2"/><text y="5" font-family="system-ui" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle">A</text></g>
  <g transform="translate(230, 60)" filter="url(#gShadow)"><circle r="20" fill="#0284c7" stroke="#ffffff" stroke-width="2"/><text y="5" font-family="system-ui" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle">B</text></g>
  <g transform="translate(230, 160)" filter="url(#gShadow)"><circle r="20" fill="#0284c7" stroke="#ffffff" stroke-width="2"/><text y="5" font-family="system-ui" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle">C</text></g>
  <g transform="translate(430, 60)" filter="url(#gShadow)"><circle r="20" fill="#059669" stroke="#ffffff" stroke-width="2"/><text y="5" font-family="system-ui" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle">D</text></g>
  <g transform="translate(430, 160)" filter="url(#gShadow)"><circle r="20" fill="#059669" stroke="#ffffff" stroke-width="2"/><text y="5" font-family="system-ui" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle">E</text></g>
  <g transform="translate(580, 110)" filter="url(#gShadow)"><circle r="20" fill="#dc2626" stroke="#ffffff" stroke-width="2"/><text y="5" font-family="system-ui" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle">Z</text></g>

  <!-- Caption -->
  <text x="340" y="226" font-family="system-ui, sans-serif" font-size="11" font-style="italic" fill="#64748b" text-anchor="middle">{_escape(caption)}</text>
</svg>"""


# ==============================================================================
# 4. DIGITAL LOGIC: FULL ADDER / LOGIC GATES CIRCUIT
# ==============================================================================
def generate_logic_gate_diagram(
    caption: str = "Figure: Digital Logic Full Adder Circuit Schematic"
) -> str:
    """Generates a full adder logic gate circuit diagram."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 250" width="100%" height="250" class="smartqp-diagram smartqp-logic">
  <defs>
    <filter id="logicShadow" x="-5%" y="-5%" width="110%" height="115%">
      <feDropShadow dx="0" dy="2" stdDeviation="2" flood-opacity="0.08" />
    </filter>
  </defs>

  <rect width="720" height="250" rx="12" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="26" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#1e293b">Full Adder Combinational Logic Circuit</text>

  <!-- Input Lines -->
  <!-- A -->
  <text x="35" y="75" font-family="monospace" font-size="13" font-weight="700" fill="#1e293b">A</text>
  <line x1="55" y1="70" x2="180" y2="70" stroke="#334155" stroke-width="2" />
  <!-- B -->
  <text x="35" y="105" font-family="monospace" font-size="13" font-weight="700" fill="#1e293b">B</text>
  <line x1="55" y1="100" x2="180" y2="100" stroke="#334155" stroke-width="2" />
  <!-- Cin -->
  <text x="25" y="155" font-family="monospace" font-size="13" font-weight="700" fill="#1e293b">Cin</text>
  <line x1="55" y1="150" x2="380" y2="150" stroke="#334155" stroke-width="2" />

  <!-- Tap A and B down to AND1 -->
  <circle cx="100" cy="70" r="3.5" fill="#334155" />
  <line x1="100" y1="70" x2="100" y2="185" stroke="#334155" stroke-width="2" />
  <line x1="100" y1="185" x2="180" y2="185" stroke="#334155" stroke-width="2" />

  <circle cx="120" cy="100" r="3.5" fill="#334155" />
  <line x1="120" y1="100" x2="120" y2="205" stroke="#334155" stroke-width="2" />
  <line x1="120" y1="205" x2="180" y2="205" stroke="#334155" stroke-width="2" />

  <!-- XOR Gate 1 (A ⊕ B) -->
  <g transform="translate(180, 60)" filter="url(#logicShadow)">
    <rect width="80" height="50" rx="8" fill="#4f46e5" stroke="#3730a3" stroke-width="1.5" />
    <text x="40" y="30" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">XOR 1</text>
  </g>

  <!-- AND Gate 1 (A · B) -->
  <g transform="translate(180, 170)" filter="url(#logicShadow)">
    <rect width="80" height="50" rx="8" fill="#0284c7" stroke="#0369a1" stroke-width="1.5" />
    <text x="40" y="30" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">AND 1</text>
  </g>

  <!-- Connect XOR1 output to XOR2 and AND2 -->
  <line x1="260" y1="85" x2="380" y2="85" stroke="#334155" stroke-width="2" />
  <circle cx="310" cy="85" r="3.5" fill="#334155" />
  <line x1="310" y1="85" x2="310" y2="120" stroke="#334155" stroke-width="2" />
  <line x1="310" y1="120" x2="380" y2="120" stroke="#334155" stroke-width="2" />

  <!-- Tap Cin up to XOR2 -->
  <circle cx="340" cy="150" r="3.5" fill="#334155" />
  <line x1="340" y1="150" x2="340" y2="105" stroke="#334155" stroke-width="2" />
  <line x1="340" y1="105" x2="380" y2="105" stroke="#334155" stroke-width="2" />

  <!-- XOR Gate 2 (Sum) -->
  <g transform="translate(380, 75)" filter="url(#logicShadow)">
    <rect width="80" height="50" rx="8" fill="#4f46e5" stroke="#3730a3" stroke-width="1.5" />
    <text x="40" y="30" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">XOR 2</text>
  </g>

  <!-- Output SUM -->
  <line x1="460" y1="100" x2="650" y2="100" stroke="#4f46e5" stroke-width="2.5" />
  <text x="660" y="105" font-family="monospace" font-size="13" font-weight="700" fill="#4f46e5">SUM = A ⊕ B ⊕ Cin</text>

  <!-- AND Gate 2 (Cin · (A ⊕ B)) -->
  <g transform="translate(380, 135)" filter="url(#logicShadow)">
    <rect width="80" height="50" rx="8" fill="#0284c7" stroke="#0369a1" stroke-width="1.5" />
    <text x="40" y="30" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">AND 2</text>
  </g>

  <!-- Connect AND1 and AND2 outputs to OR gate -->
  <line x1="460" y1="160" x2="520" y2="160" stroke="#334155" stroke-width="2" />
  <line x1="520" y1="160" x2="520" y2="185" stroke="#334155" stroke-width="2" />
  <line x1="520" y1="185" x2="550" y2="185" stroke="#334155" stroke-width="2" />

  <line x1="260" y1="195" x2="520" y2="195" stroke="#334155" stroke-width="2" />
  <line x1="520" y1="195" x2="520" y2="205" stroke="#334155" stroke-width="2" />
  <line x1="520" y1="205" x2="550" y2="205" stroke="#334155" stroke-width="2" />

  <!-- OR Gate (Cout) -->
  <g transform="translate(550, 175)" filter="url(#logicShadow)">
    <rect width="75" height="45" rx="8" fill="#d97706" stroke="#b45309" stroke-width="1.5" />
    <text x="37" y="27" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">OR</text>
  </g>

  <!-- Output CARRY OUT -->
  <line x1="625" y1="197" x2="650" y2="197" stroke="#d97706" stroke-width="2.5" />
  <text x="660" y="202" font-family="monospace" font-size="12" font-weight="700" fill="#d97706">Cout</text>

  <!-- Footer Caption -->
  <text x="360" y="240" font-family="system-ui, sans-serif" font-size="11" font-style="italic" fill="#64748b" text-anchor="middle">{_escape(caption)}</text>
</svg>"""


# ==============================================================================
# 5. DATABASE SYSTEMS: ENTITY-RELATIONSHIP (ER) DIAGRAM
# ==============================================================================
def generate_er_diagram(
    caption: str = "Figure: Database Entity-Relationship (ER) Schema"
) -> str:
    """Generates an Entity-Relationship (ER) diagram with attributes and cardinality."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 740 240" width="100%" height="240" class="smartqp-diagram smartqp-er">
  <defs>
    <filter id="erShadow" x="-5%" y="-5%" width="110%" height="115%">
      <feDropShadow dx="0" dy="2" stdDeviation="2" flood-opacity="0.08" />
    </filter>
  </defs>

  <rect width="740" height="240" rx="12" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="26" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#1e293b">Entity-Relationship Conceptual Model</text>

  <!-- Entity 1: STUDENT (Left) -->
  <g transform="translate(140, 100)" filter="url(#erShadow)">
    <rect width="130" height="48" rx="4" fill="#4f46e5" stroke="#3730a3" stroke-width="2" />
    <text x="65" y="29" font-family="system-ui, sans-serif" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle">STUDENT</text>
  </g>

  <!-- Attributes for STUDENT -->
  <!-- Student_ID (Primary Key) -->
  <line x1="205" y1="100" x2="130" y2="55" stroke="#64748b" stroke-width="1.5" />
  <g transform="translate(80, 35)">
    <ellipse cx="50" cy="20" rx="50" ry="18" fill="#ffffff" stroke="#4f46e5" stroke-width="1.5" />
    <text x="50" y="24" font-family="system-ui, sans-serif" font-size="10" font-weight="700" text-decoration="underline" fill="#1e293b" text-anchor="middle">Student_ID</text>
  </g>

  <!-- Name -->
  <line x1="205" y1="100" x2="230" y2="55" stroke="#64748b" stroke-width="1.5" />
  <g transform="translate(195, 35)">
    <ellipse cx="40" cy="20" rx="40" ry="18" fill="#ffffff" stroke="#4f46e5" stroke-width="1.5" />
    <text x="40" y="24" font-family="system-ui, sans-serif" font-size="10" font-weight="600" fill="#1e293b" text-anchor="middle">Name</text>
  </g>

  <!-- Relationship: ENROLLS (Center Diamond) -->
  <line x1="270" y1="124" x2="340" y2="124" stroke="#334155" stroke-width="2" />
  <text x="295" y="116" font-family="monospace" font-size="13" font-weight="700" fill="#4f46e5">M</text>

  <g transform="translate(340, 94)" filter="url(#erShadow)">
    <polygon points="45,0 90,30 45,60 0,30" fill="#d97706" stroke="#b45309" stroke-width="1.5" />
    <text x="45" y="34" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">ENROLLS</text>
  </g>

  <line x1="430" y1="124" x2="500" y2="124" stroke="#334155" stroke-width="2" />
  <text x="470" y="116" font-family="monospace" font-size="13" font-weight="700" fill="#0284c7">N</text>

  <!-- Entity 2: COURSE (Right) -->
  <g transform="translate(500, 100)" filter="url(#erShadow)">
    <rect width="130" height="48" rx="4" fill="#0284c7" stroke="#0369a1" stroke-width="2" />
    <text x="65" y="29" font-family="system-ui, sans-serif" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle">COURSE</text>
  </g>

  <!-- Attributes for COURSE -->
  <!-- Course_Code (Primary Key) -->
  <line x1="565" y1="100" x2="520" y2="55" stroke="#64748b" stroke-width="1.5" />
  <g transform="translate(470, 35)">
    <ellipse cx="50" cy="20" rx="50" ry="18" fill="#ffffff" stroke="#0284c7" stroke-width="1.5" />
    <text x="50" y="24" font-family="system-ui, sans-serif" font-size="10" font-weight="700" text-decoration="underline" fill="#1e293b" text-anchor="middle">Course_Code</text>
  </g>

  <!-- Credits -->
  <line x1="565" y1="100" x2="625" y2="55" stroke="#64748b" stroke-width="1.5" />
  <g transform="translate(590, 35)">
    <ellipse cx="40" cy="20" rx="40" ry="18" fill="#ffffff" stroke="#0284c7" stroke-width="1.5" />
    <text x="40" y="24" font-family="system-ui, sans-serif" font-size="10" font-weight="600" fill="#1e293b" text-anchor="middle">Credits</text>
  </g>

  <!-- Relationship Attribute: Grade -->
  <line x1="385" y1="154" x2="385" y2="185" stroke="#64748b" stroke-width="1.5" />
  <g transform="translate(345, 185)">
    <ellipse cx="40" cy="18" rx="40" ry="16" fill="#ffffff" stroke="#d97706" stroke-width="1.5" />
    <text x="40" y="22" font-family="system-ui, sans-serif" font-size="10" font-weight="600" fill="#1e293b" text-anchor="middle">Grade</text>
  </g>

  <!-- Footer Caption -->
  <text x="370" y="232" font-family="system-ui, sans-serif" font-size="11" font-style="italic" fill="#64748b" text-anchor="middle">{_escape(caption)}</text>
</svg>"""


# ==============================================================================
# 6. SOFTWARE ENGINEERING: 3-TIER ARCHITECTURE
# ==============================================================================
def generate_system_arch_diagram(
    caption: str = "Figure: 3-Tier Enterprise Client-Server Architecture"
) -> str:
    """Generates a 3-tier web / system architecture diagram."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 740 240" width="100%" height="240" class="smartqp-diagram smartqp-arch">
  <defs>
    <filter id="archShadow" x="-5%" y="-5%" width="110%" height="115%">
      <feDropShadow dx="0" dy="2" stdDeviation="2" flood-opacity="0.08" />
    </filter>
    <marker id="biArrowStart" viewBox="0 0 10 10" refX="2" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 8 1 L 0 5 L 8 9 z" fill="#475569" />
    </marker>
    <marker id="biArrowEnd" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
      <path d="M 0 1 L 8 5 L 0 9 z" fill="#475569" />
    </marker>
  </defs>

  <rect width="740" height="240" rx="12" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="26" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#1e293b">Multi-Tier System Architecture</text>

  <!-- Tier 1: Presentation Tier (Client) -->
  <g transform="translate(40, 50)" filter="url(#archShadow)">
    <rect width="180" height="135" rx="10" fill="#ffffff" stroke="#4f46e5" stroke-width="2" />
    <rect width="180" height="28" rx="10" fill="#4f46e5" />
    <text x="90" y="19" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">TIER 1: PRESENTATION</text>
    <rect x="20" y="42" width="140" height="32" rx="6" fill="#e0e7ff" />
    <text x="90" y="62" font-family="system-ui, sans-serif" font-size="10" font-weight="600" fill="#3730a3" text-anchor="middle">Web App (React/Vite)</text>
    <rect x="20" y="85" width="140" height="32" rx="6" fill="#e0e7ff" />
    <text x="90" y="105" font-family="system-ui, sans-serif" font-size="10" font-weight="600" fill="#3730a3" text-anchor="middle">Mobile / REST API Client</text>
  </g>

  <!-- Channel 1 <-> 2 -->
  <line x1="220" y1="117" x2="280" y2="117" stroke="#475569" stroke-width="2" marker-start="url(#biArrowStart)" marker-end="url(#biArrowEnd)" />
  <text x="250" y="110" font-family="monospace" font-size="9" font-weight="700" fill="#475569" text-anchor="middle">HTTPS / JSON</text>

  <!-- Tier 2: Application / Business Logic Tier -->
  <g transform="translate(280, 50)" filter="url(#archShadow)">
    <rect width="180" height="135" rx="10" fill="#ffffff" stroke="#0284c7" stroke-width="2" />
    <rect width="180" height="28" rx="10" fill="#0284c7" />
    <text x="90" y="19" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">TIER 2: APPLICATION</text>
    <rect x="20" y="42" width="140" height="32" rx="6" fill="#e0f2fe" />
    <text x="90" y="62" font-family="system-ui, sans-serif" font-size="10" font-weight="600" fill="#0369a1" text-anchor="middle">FastAPI Gateway &amp; Auth</text>
    <rect x="20" y="85" width="140" height="32" rx="6" fill="#e0f2fe" />
    <text x="90" y="105" font-family="system-ui, sans-serif" font-size="10" font-weight="600" fill="#0369a1" text-anchor="middle">AI Question &amp; Diagram Engine</text>
  </g>

  <!-- Channel 2 <-> 3 -->
  <line x1="460" y1="117" x2="520" y2="117" stroke="#475569" stroke-width="2" marker-start="url(#biArrowStart)" marker-end="url(#biArrowEnd)" />
  <text x="490" y="110" font-family="monospace" font-size="9" font-weight="700" fill="#475569" text-anchor="middle">SQL / ORM</text>

  <!-- Tier 3: Data Tier (Database & Storage) -->
  <g transform="translate(520, 50)" filter="url(#archShadow)">
    <rect width="180" height="135" rx="10" fill="#ffffff" stroke="#059669" stroke-width="2" />
    <rect width="180" height="28" rx="10" fill="#059669" />
    <text x="90" y="19" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">TIER 3: DATA STORAGE</text>
    <rect x="20" y="42" width="140" height="32" rx="6" fill="#d1fae5" />
    <text x="90" y="62" font-family="system-ui, sans-serif" font-size="10" font-weight="600" fill="#047857" text-anchor="middle">PostgreSQL / SQLite RDBMS</text>
    <rect x="20" y="85" width="140" height="32" rx="6" fill="#d1fae5" />
    <text x="90" y="105" font-family="system-ui, sans-serif" font-size="10" font-weight="600" fill="#047857" text-anchor="middle">Syllabus Embeddings &amp; Blobs</text>
  </g>

  <!-- Footer Caption -->
  <text x="370" y="228" font-family="system-ui, sans-serif" font-size="11" font-style="italic" fill="#64748b" text-anchor="middle">{_escape(caption)}</text>
</svg>"""


# ==============================================================================
# 7. AUTOMATA & STATE MACHINES: FINITE STATE MACHINE (DFA)
# ==============================================================================
def generate_state_machine_diagram(
    caption: str = "Figure: Deterministic Finite Automaton (DFA) State Transition"
) -> str:
    """Generates a DFA state machine diagram."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 230" width="100%" height="230" class="smartqp-diagram smartqp-dfa">
  <defs>
    <filter id="dfaShadow" x="-10%" y="-10%" width="120%" height="120%">
      <feDropShadow dx="0" dy="2" stdDeviation="2" flood-opacity="0.1" />
    </filter>
    <marker id="dfaArrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 8 5 L 0 9 z" fill="#334155" />
    </marker>
  </defs>

  <rect width="680" height="230" rx="12" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="26" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#1e293b">DFA Accepting Strings Ending with '01'</text>

  <!-- Start Arrow to q0 -->
  <line x1="50" y1="110" x2="110" y2="110" stroke="#334155" stroke-width="2" marker-end="url(#dfaArrow)" />
  <text x="75" y="100" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#334155">START</text>

  <!-- State q0 (Start State) -->
  <g transform="translate(140, 110)" filter="url(#dfaShadow)">
    <circle r="28" fill="#4f46e5" stroke="#3730a3" stroke-width="2" />
    <text y="5" font-family="system-ui, sans-serif" font-size="14" font-weight="700" fill="#ffffff" text-anchor="middle">q₀</text>
  </g>

  <!-- Self loop on q0 for '1' -->
  <path d="M 125 85 C 110 40, 170 40, 155 85" fill="none" stroke="#334155" stroke-width="2" marker-end="url(#dfaArrow)" />
  <text x="140" y="42" font-family="monospace" font-size="12" font-weight="700" fill="#1e293b" text-anchor="middle">1</text>

  <!-- Transition q0 -> q1 on '0' -->
  <line x1="168" y1="110" x2="312" y2="110" stroke="#334155" stroke-width="2" marker-end="url(#dfaArrow)" />
  <text x="240" y="100" font-family="monospace" font-size="13" font-weight="700" fill="#0284c7" text-anchor="middle">0</text>

  <!-- State q1 -->
  <g transform="translate(340, 110)" filter="url(#dfaShadow)">
    <circle r="28" fill="#0284c7" stroke="#0369a1" stroke-width="2" />
    <text y="5" font-family="system-ui, sans-serif" font-size="14" font-weight="700" fill="#ffffff" text-anchor="middle">q₁</text>
  </g>

  <!-- Self loop on q1 for '0' -->
  <path d="M 325 85 C 310 40, 370 40, 355 85" fill="none" stroke="#334155" stroke-width="2" marker-end="url(#dfaArrow)" />
  <text x="340" y="42" font-family="monospace" font-size="12" font-weight="700" fill="#1e293b" text-anchor="middle">0</text>

  <!-- Transition q1 -> q2 on '1' -->
  <line x1="368" y1="110" x2="512" y2="110" stroke="#334155" stroke-width="2" marker-end="url(#dfaArrow)" />
  <text x="440" y="100" font-family="monospace" font-size="13" font-weight="700" fill="#059669" text-anchor="middle">1</text>

  <!-- State q2 (Accepting / Final State - Double Circle) -->
  <g transform="translate(540, 110)" filter="url(#dfaShadow)">
    <circle r="28" fill="#059669" stroke="#047857" stroke-width="2" />
    <circle r="22" fill="none" stroke="#ffffff" stroke-width="2" />
    <text y="5" font-family="system-ui, sans-serif" font-size="14" font-weight="700" fill="#ffffff" text-anchor="middle">q₂</text>
  </g>

  <!-- Transition q2 -> q1 on '0' (bottom curve) -->
  <path d="M 520 130 C 460 180, 420 180, 360 130" fill="none" stroke="#334155" stroke-width="2" marker-end="url(#dfaArrow)" />
  <text x="440" y="180" font-family="monospace" font-size="12" font-weight="700" fill="#0284c7" text-anchor="middle">0</text>

  <!-- Transition q2 -> q0 on '1' (wide bottom curve) -->
  <path d="M 540 140 C 480 215, 200 215, 140 140" fill="none" stroke="#334155" stroke-width="1.5" stroke-dasharray="3,3" marker-end="url(#dfaArrow)" />
  <text x="340" y="205" font-family="monospace" font-size="12" font-weight="700" fill="#4f46e5" text-anchor="middle">1</text>

  <!-- Footer Caption -->
  <text x="340" y="220" font-family="system-ui, sans-serif" font-size="11" font-style="italic" fill="#64748b" text-anchor="middle">{_escape(caption)}</text>
</svg>"""


# ==============================================================================
# 8. MATHEMATICS & ENGINEERING PLOTS: COORDINATE CURVE
# ==============================================================================
def generate_curve_diagram(
    caption: str = "Figure: Sigmoid Activation / Loss Optimization Curve"
) -> str:
    """Generates an X-Y coordinate curve plot."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 240" width="100%" height="240" class="smartqp-diagram smartqp-plot">
  <defs>
    <marker id="plotArrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 8 5 L 0 9 z" fill="#334155" />
    </marker>
  </defs>

  <rect width="680" height="240" rx="12" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="26" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#1e293b">Coordinate Function Plot: σ(z) = 1 / (1 + e⁻ᶻ)</text>

  <!-- Grid Lines -->
  <line x1="80" y1="60" x2="620" y2="60" stroke="#e2e8f0" stroke-width="1" stroke-dasharray="2,2" />
  <line x1="80" y1="120" x2="620" y2="120" stroke="#e2e8f0" stroke-width="1" stroke-dasharray="2,2" />
  <line x1="80" y1="180" x2="620" y2="180" stroke="#e2e8f0" stroke-width="1" stroke-dasharray="2,2" />

  <!-- Y Axis -->
  <line x1="350" y1="200" x2="350" y2="40" stroke="#334155" stroke-width="2" marker-end="url(#plotArrow)" />
  <text x="340" y="45" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#334155" text-anchor="end">y = σ(z)</text>

  <!-- X Axis -->
  <line x1="60" y1="180" x2="640" y2="180" stroke="#334155" stroke-width="2" marker-end="url(#plotArrow)" />
  <text x="645" y="195" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#334155">z</text>

  <!-- Axis Ticks & Labels -->
  <!-- y = 1.0 -->
  <line x1="344" y1="60" x2="356" y2="60" stroke="#334155" stroke-width="2" />
  <text x="338" y="64" font-family="monospace" font-size="10" font-weight="600" fill="#64748b" text-anchor="end">1.0</text>

  <!-- y = 0.5 -->
  <line x1="344" y1="120" x2="356" y2="120" stroke="#334155" stroke-width="2" />
  <text x="338" y="124" font-family="monospace" font-size="10" font-weight="600" fill="#64748b" text-anchor="end">0.5</text>

  <!-- Origin (0,0) -->
  <text x="338" y="195" font-family="monospace" font-size="10" font-weight="600" fill="#64748b" text-anchor="end">0.0</text>

  <!-- x ticks -->
  <text x="180" y="195" font-family="monospace" font-size="10" font-weight="600" fill="#64748b" text-anchor="middle">-4</text>
  <text x="265" y="195" font-family="monospace" font-size="10" font-weight="600" fill="#64748b" text-anchor="middle">-2</text>
  <text x="435" y="195" font-family="monospace" font-size="10" font-weight="600" fill="#64748b" text-anchor="middle">+2</text>
  <text x="520" y="195" font-family="monospace" font-size="10" font-weight="600" fill="#64748b" text-anchor="middle">+4</text>

  <!-- Sigmoid Smooth S-Curve -->
  <path d="M 80 178 C 220 178, 300 150, 350 120 C 400 90, 480 62, 620 62" fill="none" stroke="#4f46e5" stroke-width="3.5" />

  <!-- Center inflection point (0, 0.5) -->
  <circle cx="350" cy="120" r="5" fill="#d97706" stroke="#ffffff" stroke-width="2" />
  <text x="365" y="125" font-family="system-ui, sans-serif" font-size="10" font-weight="700" fill="#d97706">(0, 0.5)</text>

  <!-- Caption -->
  <text x="340" y="230" font-family="system-ui, sans-serif" font-size="11" font-style="italic" fill="#64748b" text-anchor="middle">{_escape(caption)}</text>
</svg>"""


# ==============================================================================
# 9. NEURAL NETWORKS & DEEP LEARNING (ADAM, BACKPROP, CNN, PERCEPTRON, MLP)
# ==============================================================================
def generate_adam_diagram(
    w_init: float = 1.0,
    lr: float = 0.1,
    beta1: float = 0.9,
    beta2: float = 0.999,
    eps: str = "1e-8",
    grads: Tuple[float, float] = (0.2, 0.1),
    caption: str = "Adam Optimizer Parameter & Moment Update Flow"
) -> str:
    """Generates an SVG computational graph for the Adam optimizer weight update."""
    g1, g2 = grads[0], grads[1]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 260" width="100%" height="260" class="smartqp-diagram smartqp-adam">
  <defs>
    <filter id="adamShadow" x="-5%" y="-5%" width="110%" height="115%">
      <feDropShadow dx="0" dy="2" stdDeviation="3" flood-opacity="0.1" />
    </filter>
    <marker id="adamArrow" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 8 5 L 0 9 z" fill="#64748b" />
    </marker>
  </defs>

  <rect width="780" height="260" rx="16" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="32" font-family="system-ui, sans-serif" font-size="13" font-weight="700" fill="#1e293b">{_escape(caption)}</text>
  <text x="24" y="52" font-family="system-ui, sans-serif" font-size="11" fill="#64748b">
    Parameters: w₀ = {w_init} | η = {lr} | β₁ = {beta1} | β₂ = {beta2} | ε = {eps} | Gradients: g₁ = {g1}, g₂ = {g2}
  </text>

  <!-- Node 1: Loss & Gradient -->
  <g transform="translate(30, 85)" filter="url(#adamShadow)">
    <rect width="130" height="95" rx="12" fill="#4f46e5" />
    <text x="65" y="28" font-family="system-ui" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">Step 1: Compute</text>
    <text x="65" y="50" font-family="system-ui" font-size="13" font-weight="800" fill="#ffffff" text-anchor="middle">gₜ = ∇L(wₜ)</text>
    <text x="65" y="74" font-family="system-ui" font-size="10" fill="#c7d2fe" text-anchor="middle">g₁={g1}, g₂={g2}</text>
  </g>

  <line x1="160" y1="132" x2="200" y2="132" stroke="#64748b" stroke-width="2" marker-end="url(#adamArrow)" />

  <!-- Node 2: First & Second Moments -->
  <g transform="translate(200, 75)" filter="url(#adamShadow)">
    <rect width="170" height="115" rx="12" fill="#0284c7" />
    <text x="85" y="26" font-family="system-ui" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">Step 2: Update Moments</text>
    <text x="85" y="52" font-family="monospace" font-size="11" font-weight="700" fill="#e0f2fe" text-anchor="middle">mₜ = β₁mₜ₋₁ + (1-β₁)gₜ</text>
    <text x="85" y="80" font-family="monospace" font-size="11" font-weight="700" fill="#e0f2fe" text-anchor="middle">vₜ = β₂vₜ₋₁ + (1-β₂)gₜ²</text>
    <text x="85" y="102" font-family="system-ui" font-size="9" fill="#bae6fd" text-anchor="middle">m₀ = 0, v₀ = 0 (Init)</text>
  </g>

  <line x1="370" y1="132" x2="410" y2="132" stroke="#64748b" stroke-width="2" marker-end="url(#adamArrow)" />

  <!-- Node 3: Bias Corrections -->
  <g transform="translate(410, 75)" filter="url(#adamShadow)">
    <rect width="160" height="115" rx="12" fill="#059669" />
    <text x="80" y="26" font-family="system-ui" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">Step 3: Bias Correction</text>
    <text x="80" y="55" font-family="monospace" font-size="12" font-weight="700" fill="#d1fae5" text-anchor="middle">m̂ₜ = mₜ / (1 - β₁ᵗ)</text>
    <text x="80" y="84" font-family="monospace" font-size="12" font-weight="700" fill="#d1fae5" text-anchor="middle">v̂ₜ = vₜ / (1 - β₂ᵗ)</text>
    <text x="80" y="102" font-family="system-ui" font-size="9" fill="#a7f3d0" text-anchor="middle">Corrects cold-start bias</text>
  </g>

  <line x1="570" y1="132" x2="610" y2="132" stroke="#64748b" stroke-width="2" marker-end="url(#adamArrow)" />

  <!-- Node 4: Final Parameter Update -->
  <g transform="translate(610, 85)" filter="url(#adamShadow)">
    <rect width="145" height="95" rx="12" fill="#d97706" />
    <text x="72" y="26" font-family="system-ui" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">Step 4: Update Weight</text>
    <text x="72" y="52" font-family="monospace" font-size="11" font-weight="800" fill="#fef3c7" text-anchor="middle">wₜ₊₁ = wₜ -</text>
    <text x="72" y="70" font-family="monospace" font-size="10" font-weight="800" fill="#fef3c7" text-anchor="middle">η · m̂ₜ / (√v̂ₜ + ε)</text>
  </g>

  <text x="390" y="240" font-family="system-ui, sans-serif" font-size="11" font-style="italic" fill="#64748b" text-anchor="middle">{_escape(caption)}</text>
</svg>"""


def generate_backprop_diagram(
    w1: float = 0.5,
    w2: float = -0.5,
    x: float = 1.0,
    t: float = 0.0,
    lr: float = 0.5,
    caption: str = "Backpropagation Computational Graph & Signal Flow"
) -> str:
    """Generates an SVG for forward activation and backward gradient calculation."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 250" width="100%" height="250" class="smartqp-diagram smartqp-backprop">
  <defs>
    <filter id="bpShadow" x="-5%" y="-5%" width="110%" height="115%">
      <feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-opacity="0.1" />
    </filter>
    <marker id="fwdArrow" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 8 5 L 0 9 z" fill="#4f46e5" />
    </marker>
    <marker id="bwdArrow" viewBox="0 0 10 10" refX="2" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 8 1 L 0 5 L 8 9 z" fill="#dc2626" />
    </marker>
  </defs>

  <rect width="760" height="250" rx="14" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="28" font-family="system-ui, sans-serif" font-size="13" font-weight="700" fill="#1e293b">{_escape(caption)}</text>
  <text x="24" y="46" font-family="system-ui, sans-serif" font-size="11" fill="#64748b">
    Inputs: x = {x} | Target: t = {t} | Weights: w₁ = {w1}, w₂ = {w2} | Learning Rate η = {lr}
  </text>

  <!-- Input Node -->
  <g transform="translate(60, 115)" filter="url(#bpShadow)">
    <circle r="26" fill="#4f46e5" stroke="#ffffff" stroke-width="2" />
    <text y="5" font-family="system-ui" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle">x={x}</text>
  </g>

  <!-- Forward Connection 1 -->
  <line x1="86" y1="110" x2="274" y2="110" stroke="#4f46e5" stroke-width="2" marker-end="url(#fwdArrow)" />
  <text x="180" y="102" font-family="monospace" font-size="11" font-weight="700" fill="#4f46e5" text-anchor="middle">w₁ = {w1}</text>

  <!-- Backward Gradient Connection 1 -->
  <line x1="86" y1="125" x2="274" y2="125" stroke="#dc2626" stroke-width="1.8" stroke-dasharray="4,3" marker-start="url(#bwdArrow)" />
  <text x="180" y="140" font-family="monospace" font-size="10" font-weight="700" fill="#dc2626" text-anchor="middle">∂E/∂w₁ = δ_h · x</text>

  <!-- Hidden Neuron -->
  <g transform="translate(300, 115)" filter="url(#bpShadow)">
    <circle r="26" fill="#0284c7" stroke="#ffffff" stroke-width="2" />
    <text y="0" font-family="system-ui" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">h = σ(z₁)</text>
    <text y="14" font-family="system-ui" font-size="9" fill="#e0f2fe" text-anchor="middle">Hidden</text>
  </g>

  <!-- Forward Connection 2 -->
  <line x1="326" y1="110" x2="514" y2="110" stroke="#4f46e5" stroke-width="2" marker-end="url(#fwdArrow)" />
  <text x="420" y="102" font-family="monospace" font-size="11" font-weight="700" fill="#4f46e5" text-anchor="middle">w₂ = {w2}</text>

  <!-- Backward Gradient Connection 2 -->
  <line x1="326" y1="125" x2="514" y2="125" stroke="#dc2626" stroke-width="1.8" stroke-dasharray="4,3" marker-start="url(#bwdArrow)" />
  <text x="420" y="140" font-family="monospace" font-size="10" font-weight="700" fill="#dc2626" text-anchor="middle">∂E/∂w₂ = δ_o · h</text>

  <!-- Output Neuron -->
  <g transform="translate(540, 115)" filter="url(#bpShadow)">
    <circle r="26" fill="#059669" stroke="#ffffff" stroke-width="2" />
    <text y="0" font-family="system-ui" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">y = σ(z₂)</text>
    <text y="14" font-family="system-ui" font-size="9" fill="#d1fae5" text-anchor="middle">Output</text>
  </g>

  <!-- Error Loss Box -->
  <line x1="566" y1="115" x2="630" y2="115" stroke="#4f46e5" stroke-width="2" marker-end="url(#fwdArrow)" />
  <g transform="translate(630, 85)" filter="url(#bpShadow)">
    <rect width="105" height="60" rx="8" fill="#d97706" />
    <text x="52" y="24" font-family="system-ui" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">Loss E(w)</text>
    <text x="52" y="44" font-family="monospace" font-size="10" font-weight="700" fill="#fef3c7" text-anchor="middle">½(y - t)²</text>
  </g>

  <!-- Legend -->
  <line x1="180" y1="225" x2="220" y2="225" stroke="#4f46e5" stroke-width="2" marker-end="url(#fwdArrow)" />
  <text x="230" y="228" font-family="system-ui" font-size="10" fill="#475569">Forward Activations</text>
  <line x1="420" y1="225" x2="460" y2="225" stroke="#dc2626" stroke-width="2" stroke-dasharray="4,3" marker-start="url(#bwdArrow)" />
  <text x="470" y="228" font-family="system-ui" font-size="10" fill="#dc2626">Backpropagated Error Signals (δ)</text>
</svg>"""


def generate_perceptron_diagram(
    caption: str = "Figure: Single Layer Perceptron Architecture"
) -> str:
    """Generates an SVG of a single artificial neuron / perceptron."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 220" width="100%" height="220" class="smartqp-diagram smartqp-perceptron">
  <defs>
    <filter id="pShadow" x="-5%" y="-5%" width="110%" height="115%">
      <feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-opacity="0.1" />
    </filter>
    <marker id="pArrow" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 8 5 L 0 9 z" fill="#64748b" />
    </marker>
  </defs>

  <rect width="720" height="220" rx="14" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="26" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#1e293b">{_escape(caption)}</text>

  <!-- Inputs x0 (bias), x1, x2, xn -->
  <g transform="translate(60, 45)" filter="url(#pShadow)"><circle r="18" fill="#4f46e5"/><text y="4" font-family="system-ui" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">x₀=+1</text></g>
  <g transform="translate(60, 90)" filter="url(#pShadow)"><circle r="18" fill="#4f46e5"/><text y="4" font-family="system-ui" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">x₁</text></g>
  <g transform="translate(60, 135)" filter="url(#pShadow)"><circle r="18" fill="#4f46e5"/><text y="4" font-family="system-ui" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">x₂</text></g>
  <g transform="translate(60, 180)" filter="url(#pShadow)"><circle r="18" fill="#4f46e5"/><text y="4" font-family="system-ui" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">x_n</text></g>

  <!-- Connectors with weights -->
  <line x1="78" y1="45" x2="275" y2="110" stroke="#64748b" stroke-width="1.8" marker-end="url(#pArrow)" />
  <text x="170" y="65" font-family="monospace" font-size="10" font-weight="700" fill="#4f46e5">w₀ (bias)</text>

  <line x1="78" y1="90" x2="275" y2="110" stroke="#64748b" stroke-width="1.8" marker-end="url(#pArrow)" />
  <text x="170" y="95" font-family="monospace" font-size="10" font-weight="700" fill="#4f46e5">w₁</text>

  <line x1="78" y1="135" x2="275" y2="110" stroke="#64748b" stroke-width="1.8" marker-end="url(#pArrow)" />
  <text x="170" y="130" font-family="monospace" font-size="10" font-weight="700" fill="#4f46e5">w₂</text>

  <line x1="78" y1="180" x2="275" y2="110" stroke="#64748b" stroke-width="1.8" marker-end="url(#pArrow)" />
  <text x="170" y="160" font-family="monospace" font-size="10" font-weight="700" fill="#4f46e5">w_n</text>

  <!-- Summation Junction -->
  <g transform="translate(300, 110)" filter="url(#pShadow)">
    <circle r="26" fill="#0284c7" stroke="#ffffff" stroke-width="2" />
    <text y="6" font-family="system-ui" font-size="16" font-weight="800" fill="#ffffff" text-anchor="middle">∑</text>
  </g>

  <line x1="326" y1="110" x2="445" y2="110" stroke="#64748b" stroke-width="2" marker-end="url(#pArrow)" />
  <text x="385" y="100" font-family="monospace" font-size="11" font-weight="700" fill="#0284c7" text-anchor="middle">z = wᵀx</text>

  <!-- Activation Function -->
  <g transform="translate(445, 80)" filter="url(#pShadow)">
    <rect width="90" height="60" rx="8" fill="#059669" stroke="#ffffff" stroke-width="2" />
    <text x="45" y="26" font-family="system-ui" font-size="11" font-weight="700" fill="#ffffff" text-anchor="middle">Activation</text>
    <text x="45" y="46" font-family="system-ui" font-size="13" font-weight="800" fill="#ffffff" text-anchor="middle">f(z)</text>
  </g>

  <line x1="535" y1="110" x2="630" y2="110" stroke="#64748b" stroke-width="2.5" marker-end="url(#pArrow)" />
  <text x="660" y="115" font-family="system-ui" font-size="13" font-weight="800" fill="#1e293b">y = f(z)</text>
</svg>"""


def generate_cnn_diagram(
    W: int = 32,
    F: int = 5,
    S: int = 1,
    P: int = 0,
    C: int = 3,
    K: int = 16,
    caption: str = "Figure: 2D Convolution Spatial Transformation & Feature Maps"
) -> str:
    """Generates an SVG diagram for 2D convolution spatial transformation."""
    W_out = ((W - F + 2 * P) // S) + 1
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 740 230" width="100%" height="230" class="smartqp-diagram smartqp-cnn">
  <defs>
    <filter id="cnnShadow" x="-5%" y="-5%" width="110%" height="115%">
      <feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-opacity="0.1" />
    </filter>
    <marker id="cnnArrow" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 8 5 L 0 9 z" fill="#64748b" />
    </marker>
  </defs>

  <rect width="740" height="230" rx="14" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="26" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#1e293b">{_escape(caption)}</text>
  <text x="24" y="44" font-family="system-ui, sans-serif" font-size="10" fill="#64748b">
    Formula: W_out = ⌊(W - F + 2P)/S⌋ + 1 = ⌊({W} - {F} + {2*P})/{S}⌋ + 1 = {W_out}
  </text>

  <!-- Input Tensor -->
  <g transform="translate(50, 70)" filter="url(#cnnShadow)">
    <rect width="110" height="110" rx="6" fill="#4f46e5" fill-opacity="0.9" />
    <text x="55" y="55" font-family="system-ui" font-size="13" font-weight="800" fill="#ffffff" text-anchor="middle">{W} × {W}</text>
    <text x="55" y="75" font-family="system-ui" font-size="10" font-weight="600" fill="#c7d2fe" text-anchor="middle">{C} Channels</text>
  </g>
  <text x="105" y="200" font-family="system-ui" font-size="11" font-weight="700" fill="#1e293b" text-anchor="middle">Input Image</text>

  <text x="200" y="130" font-family="system-ui" font-size="22" font-weight="800" fill="#64748b" text-anchor="middle">∗</text>

  <!-- Kernel / Filter -->
  <g transform="translate(240, 90)" filter="url(#cnnShadow)">
    <rect width="70" height="70" rx="6" fill="#0284c7" fill-opacity="0.9" />
    <text x="35" y="38" font-family="system-ui" font-size="12" font-weight="800" fill="#ffffff" text-anchor="middle">{F} × {F}</text>
    <text x="35" y="54" font-family="system-ui" font-size="9" font-weight="600" fill="#e0f2fe" text-anchor="middle">Kernel</text>
  </g>
  <text x="275" y="180" font-family="system-ui" font-size="10" font-weight="600" fill="#64748b" text-anchor="middle">Stride = {S}, Pad = {P}</text>

  <line x1="360" y1="125" x2="430" y2="125" stroke="#64748b" stroke-width="2.5" marker-end="url(#cnnArrow)" />

  <!-- Output Feature Maps -->
  <g transform="translate(460, 80)" filter="url(#cnnShadow)">
    <!-- Layered rects for K channels -->
    <rect x="14" y="-14" width="90" height="90" rx="6" fill="#047857" fill-opacity="0.5" />
    <rect x="7" y="-7" width="90" height="90" rx="6" fill="#059669" fill-opacity="0.8" />
    <rect x="0" y="0" width="90" height="90" rx="6" fill="#10b981" />
    <text x="45" y="45" font-family="system-ui" font-size="12" font-weight="800" fill="#ffffff" text-anchor="middle">{W_out} × {W_out}</text>
    <text x="45" y="65" font-family="system-ui" font-size="10" font-weight="700" fill="#ffffff" text-anchor="middle">{K} Filters</text>
  </g>
  <text x="510" y="195" font-family="system-ui" font-size="11" font-weight="700" fill="#1e293b" text-anchor="middle">Output Feature Map</text>

  <!-- Output Shape Box -->
  <g transform="translate(600, 95)">
    <rect width="115" height="55" rx="6" fill="#f1f5f9" stroke="#cbd5e1" />
    <text x="57" y="24" font-family="system-ui" font-size="10" font-weight="700" fill="#64748b" text-anchor="middle">Output Shape</text>
    <text x="57" y="44" font-family="monospace" font-size="11" font-weight="800" fill="#0f172a" text-anchor="middle">({W_out}, {W_out}, {K})</text>
  </g>
</svg>"""


def generate_feedforward_mlp_diagram(
    caption: str = "Figure: Multi-Layer Perceptron (MLP) Topology"
) -> str:
    """Generates an SVG showing an input, hidden, and output layered network."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 220" width="100%" height="220" class="smartqp-diagram smartqp-mlp">
  <defs>
    <filter id="mlpShadow" x="-5%" y="-5%" width="110%" height="115%">
      <feDropShadow dx="0" dy="2" stdDeviation="2" flood-opacity="0.1" />
    </filter>
  </defs>

  <rect width="680" height="220" rx="14" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="24" y="24" font-family="system-ui, sans-serif" font-size="12" font-weight="700" fill="#1e293b">{_escape(caption)}</text>

  <!-- Fully Connected Lines from Input to Hidden -->
  <g stroke="#cbd5e1" stroke-width="1.2">
    <line x1="120" y1="50" x2="320" y2="40" /><line x1="120" y1="50" x2="320" y2="85" /><line x1="120" y1="50" x2="320" y2="130" /><line x1="120" y1="50" x2="320" y2="175" />
    <line x1="120" y1="110" x2="320" y2="40" /><line x1="120" y1="110" x2="320" y2="85" /><line x1="120" y1="110" x2="320" y2="130" /><line x1="120" y1="110" x2="320" y2="175" />
    <line x1="120" y1="170" x2="320" y2="40" /><line x1="120" y1="170" x2="320" y2="85" /><line x1="120" y1="170" x2="320" y2="130" /><line x1="120" y1="170" x2="320" y2="175" />
  </g>

  <!-- Lines from Hidden to Output -->
  <g stroke="#cbd5e1" stroke-width="1.2">
    <line x1="320" y1="40" x2="520" y2="75" /><line x1="320" y1="40" x2="520" y2="145" />
    <line x1="320" y1="85" x2="520" y2="75" /><line x1="320" y1="85" x2="520" y2="145" />
    <line x1="320" y1="130" x2="520" y2="75" /><line x1="320" y1="130" x2="520" y2="145" />
    <line x1="320" y1="175" x2="520" y2="75" /><line x1="320" y1="175" x2="520" y2="145" />
  </g>

  <!-- Input Layer Nodes -->
  <g transform="translate(120, 50)" filter="url(#mlpShadow)"><circle r="16" fill="#4f46e5"/><text y="4" font-family="system-ui" font-size="9" font-weight="700" fill="#fff" text-anchor="middle">x₁</text></g>
  <g transform="translate(120, 110)" filter="url(#mlpShadow)"><circle r="16" fill="#4f46e5"/><text y="4" font-family="system-ui" font-size="9" font-weight="700" fill="#fff" text-anchor="middle">x₂</text></g>
  <g transform="translate(120, 170)" filter="url(#mlpShadow)"><circle r="16" fill="#4f46e5"/><text y="4" font-family="system-ui" font-size="9" font-weight="700" fill="#fff" text-anchor="middle">x₃</text></g>
  <text x="120" y="205" font-family="system-ui" font-size="10" font-weight="700" fill="#475569" text-anchor="middle">Input (d=3)</text>

  <!-- Hidden Layer Nodes -->
  <g transform="translate(320, 40)" filter="url(#mlpShadow)"><circle r="16" fill="#0284c7"/><text y="4" font-family="system-ui" font-size="9" font-weight="700" fill="#fff" text-anchor="middle">h₁</text></g>
  <g transform="translate(320, 85)" filter="url(#mlpShadow)"><circle r="16" fill="#0284c7"/><text y="4" font-family="system-ui" font-size="9" font-weight="700" fill="#fff" text-anchor="middle">h₂</text></g>
  <g transform="translate(320, 130)" filter="url(#mlpShadow)"><circle r="16" fill="#0284c7"/><text y="4" font-family="system-ui" font-size="9" font-weight="700" fill="#fff" text-anchor="middle">h₃</text></g>
  <g transform="translate(320, 175)" filter="url(#mlpShadow)"><circle r="16" fill="#0284c7"/><text y="4" font-family="system-ui" font-size="9" font-weight="700" fill="#fff" text-anchor="middle">h₄</text></g>
  <text x="320" y="205" font-family="system-ui" font-size="10" font-weight="700" fill="#475569" text-anchor="middle">Hidden (ReLU)</text>

  <!-- Output Layer Nodes -->
  <g transform="translate(520, 75)" filter="url(#mlpShadow)"><circle r="16" fill="#059669"/><text y="4" font-family="system-ui" font-size="9" font-weight="700" fill="#fff" text-anchor="middle">y₁</text></g>
  <g transform="translate(520, 145)" filter="url(#mlpShadow)"><circle r="16" fill="#059669"/><text y="4" font-family="system-ui" font-size="9" font-weight="700" fill="#fff" text-anchor="middle">y₂</text></g>
  <text x="520" y="205" font-family="system-ui" font-size="10" font-weight="700" fill="#475569" text-anchor="middle">Output (Softmax)</text>
</svg>"""


# ==============================================================================
# STRICT AUTO-ATTACHMENT FILTER
# ==============================================================================
def attach_diagram_if_relevant(q: Dict[str, Any]) -> Dict[str, Any]:
    """
    Inspects question text, marks, and numerical parameters.
    STRICTLY restricts auto-attachment:
    - Never auto-attaches to questions with marks < 5 unless text explicitly asks for a diagram.
    - Attaches strictly when:
      1. Explicitly requested in question text:
         - Flowchart ("flowchart", "flow chart")
         - Binary Search Tree ("binary tree", "bst", "draw tree")
         - Weighted Graph ("dijkstra", "shortest path graph", "network topology", "draw graph")
         - Logic Gate Circuit ("logic gate", "circuit diagram", "half adder", "full adder", "flip flop")
         - ER Model ("er diagram", "entity relationship")
         - System Architecture ("3-tier", "client-server architecture", "draw architecture")
         - State Machine ("dfa", "nfa", "state machine", "state transition")
         - Coordinate Curve ("activation curve", "draw plot", "loss curve")
         - Neural Network ("perceptron", "feedforward", "mlp", "draw neural network")
      2. Multi-step numerical calculation with provided parameters (Adam, Backpropagation, CNN).
    """
    text = q.get("question_text", "")
    low = text.lower()
    data = q.get("data") or {}
    marks = int(q.get("marks") or q.get("band") or 10)

    # Already has a diagram attached
    if q.get("diagram_svg"):
        return q

    # 0. Data-driven figure: drawn from the same numbers the question states (graph, plot, table)
    spec = q.get("figure")
    if isinstance(spec, dict):
        try:
            from app.services.figures import render_figure
            q["diagram_svg"] = render_figure(spec)
            q["diagram_caption"] = "Figure: " + str(spec.get("title") or "Data for this question")
            q["diagram_required"] = True
            return q
        except Exception:
            pass

    # Check for explicit diagram requests in question text
    has_explicit_diagram_request = any(k in low for k in [
        "labelled diagram", "draw the architecture", "draw the model",
        "computational graph", "draw the network", "sketch the model",
        "with a neat diagram", "draw the flowchart", "draw a flowchart",
        "circuit diagram", "draw the circuit", "draw the tree", "draw a tree",
        "draw the er diagram", "entity relationship diagram", "draw the graph",
        "draw the state diagram", "draw dfa", "draw nfa", "draw the curve"
    ])

    # Rule: For questions < 5 marks, NEVER auto-attach unless explicitly requested
    if marks < 5 and not has_explicit_diagram_request:
        return q

    # 1. Adam Optimizer Step Updates (Numerical)
    if "adam" in low and ("optimis" in low or "optimiz" in low) and ("gradient" in low or "learning rate" in low or "step" in low):
        w_val = float(data.get("w", 1.0))
        grads = (0.2, 0.1)
        if isinstance(data.get("g"), list) and len(data["g"]) >= 2:
            grads = (float(data["g"][0]), float(data["g"][1]))
        else:
            gm = re.search(r"gradients?\s*(?:at\s*the\s*first\s*two\s*steps\s*are)?\s*([0-9.\-]+)\s*and\s*([0-9.\-]+)", text, re.I)
            if gm:
                try: grads = (float(gm.group(1)), float(gm.group(2)))
                except Exception: pass

        wm = re.search(r"\bw\s*=\s*([0-9.]+)", text)
        if wm:
            try: w_val = float(wm.group(1))
            except Exception: pass

        q["diagram_svg"] = generate_adam_diagram(w_init=w_val, grads=grads)
        q["diagram_caption"] = "Figure: Adam Optimizer Momentum & Parameter Update Computational Graph"
        q["diagram_required"] = True
        return q

    # 2. Backpropagation Step Calculation
    if ("backpropagation" in low or "back-prop" in low) and ("neuron" in low or "weight" in low or "gradient" in low):
        w1 = float(data.get("w1", 0.5))
        w2 = float(data.get("w2", -0.5))
        x_val = float(data.get("x", 1.0))
        t_val = float(data.get("t", 0.0))

        m_w1 = re.search(r"w1\s*=\s*([0-9.\-]+)", text, re.I)
        if m_w1:
            try: w1 = float(m_w1.group(1))
            except Exception: pass
        m_w2 = re.search(r"w2\s*=\s*([0-9.\-]+)", text, re.I)
        if m_w2:
            try: w2 = float(m_w2.group(1))
            except Exception: pass
        m_x = re.search(r"\bx\s*=\s*([0-9.\-]+)", text, re.I)
        if m_x:
            try: x_val = float(m_x.group(1))
            except Exception: pass
        m_t = re.search(r"\bt\s*=\s*([0-9.\-]+)", text, re.I)
        if m_t:
            try: t_val = float(m_t.group(1))
            except Exception: pass

        q["diagram_svg"] = generate_backprop_diagram(w1=w1, w2=w2, x=x_val, t=t_val)
        q["diagram_caption"] = "Figure: Forward Pass Activations and Backward Error Gradient Signal"
        q["diagram_required"] = True
        return q

    # 3. CNN Dimension / Feature Map Calculation
    if ("convolv" in low or "convolution" in low) and ("filter" in low or "kernel" in low) and ("stride" in low or "dimension" in low or "padding" in low):
        W = int(data.get("W", 32))
        F = int(data.get("F", 5))
        S = int(data.get("S", 1))
        P = int(data.get("P", 0))
        C = int(data.get("C", 3))
        K = int(data.get("K", 16))

        m_W = re.search(r"(\d+)\s*x\s*(\d+)", text)
        if m_W:
            try: W = int(m_W.group(1))
            except Exception: pass
        m_S = re.search(r"stride\s*(\d+)", text, re.I)
        if m_S:
            try: S = int(m_S.group(1))
            except Exception: pass
        m_P = re.search(r"padding\s*(\d+)", text, re.I)
        if m_P:
            try: P = int(m_P.group(1))
            except Exception: pass

        q["diagram_svg"] = generate_cnn_diagram(W=W, F=F, S=S, P=P, C=C, K=K)
        q["diagram_caption"] = "Figure: 2D Convolution Spatial Transformation and Kernel Receptive Field"
        q["diagram_required"] = True
        return q

    # 4. Explicit Diagram Demands across Domains (>= 5 Marks)
    if has_explicit_diagram_request and marks >= 5:
        # Flowchart
        if "flowchart" in low or "flow chart" in low:
            q["diagram_svg"] = generate_flowchart_diagram()
            q["diagram_caption"] = "Figure: Algorithm Flowchart and Decision Control Flow"
            q["diagram_required"] = True
            return q
        # Binary Search Tree
        elif re.search(r"binary (search )?tree|\bbst\b", low):
            q["diagram_svg"] = generate_tree_diagram()
            q["diagram_caption"] = "Figure: Binary Search Tree (BST) Node Hierarchy"
            q["diagram_required"] = True
            return q
        # Graph / Network
        elif False:  # generic weighted graph removed: graph questions now carry their own data figure
            q["diagram_svg"] = generate_graph_diagram()
            q["diagram_caption"] = "Figure: Weighted Graph Network & Edge Costs"
            q["diagram_required"] = True
            return q
        # Digital Logic / Circuit
        elif "circuit" in low or "logic gate" in low or "adder" in low or "flip flop" in low:
            q["diagram_svg"] = generate_logic_gate_diagram()
            q["diagram_caption"] = "Figure: Digital Logic Full Adder Circuit Schematic"
            q["diagram_required"] = True
            return q
        # Database ER Model
        elif "er diagram" in low or "entity relationship" in low:
            q["diagram_svg"] = generate_er_diagram()
            q["diagram_caption"] = "Figure: Database Entity-Relationship (ER) Schema"
            q["diagram_required"] = True
            return q
        # System Architecture
        elif re.search(r"3-tier|three-tier|multi-tier|client-server", low):
            q["diagram_svg"] = generate_system_arch_diagram()
            q["diagram_caption"] = "Figure: 3-Tier Enterprise Client-Server Architecture"
            q["diagram_required"] = True
            return q
        # State Machine / Automata
        elif re.search(r"\b(dfa|nfa)\b|finite automat|state machine|state transition diagram", low):
            q["diagram_svg"] = generate_state_machine_diagram()
            q["diagram_caption"] = "Figure: Deterministic Finite Automaton (DFA) State Transition"
            q["diagram_required"] = True
            return q
        # Perceptron / Neural Net
        elif "perceptron" in low:
            q["diagram_svg"] = generate_perceptron_diagram()
            q["diagram_caption"] = "Figure: Single Layer Perceptron Architecture with Weighted Sum"
            q["diagram_required"] = True
            return q
        # MLP / Deep Feedforward
        elif "feedforward" in low or "mlp" in low or "neural network" in low:
            q["diagram_svg"] = generate_feedforward_mlp_diagram()
            q["diagram_caption"] = "Figure: Multi-Layer Perceptron (MLP) Layer Topology & Interconnections"
            q["diagram_required"] = True
            return q
        # Math Curve
        elif re.search(r"sigmoid|activation (function )?curve", low):
            q["diagram_svg"] = generate_curve_diagram()
            q["diagram_caption"] = "Figure: Coordinate Function Plot & Characteristic Curve"
            q["diagram_required"] = True
            return q

    return q
