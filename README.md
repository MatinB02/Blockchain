# Blockchain — Graduate-Level Coursework

Selected assignments, experimental scripts, reports, and presentation materials from the graduate-level **Blockchain (Advanced Topics in Secure Computing)** course at Sharif University of Technology.

This repository focuses on proof-of-work consensus, mining incentives, network propagation, and blockchain privacy. The implementations are educational simulations and analytical models, not production blockchain software.

## Contents

| Assignment | Topics | Implementation and results |
| --- | --- | --- |
| [HW1](HW1/) | Bitcoin difficulty and mining dynamics | Historical target/difficulty analysis using `BitcoinTargets.csv`; a threaded SHA-256 proof-of-work simulator with difficulty adjustment, competing miners, forks, stale blocks, and simulated propagation delay. Includes experiment plots. |
| [HW2](HW2/) | Selfish mining and difficulty adjustment | Monte Carlo simulations of the Eyal–Sirer selfish-mining model, comparing miner revenue, forks, orphaned blocks, and wasted work across different difficulty-adjustment intervals and tie-breaking assumptions. |
| [HW3](HW3/) | Blockchain network performance | Graph-based analysis of block propagation, transmission and propagation delays, block-size/block-interval trade-offs, and the effect of removing a node on connectivity and latency. |

Each assignment directory includes its original written report and the associated Python scripts where applicable. The original course materials and reports are primarily in Persian; the scripts and this overview provide an English-language entry point.

## Selected implementations

- [Bitcoin target and difficulty analysis](HW1/Q4-codes/4.py)
- [Proof-of-work mining simulator](HW1/Q5-codes/5.py) and [fork/latency experiment](HW1/Q5-codes/5d.py)
- [Selfish-mining simulation](HW2/Q6.py)
- [Network path and propagation analysis](HW3/Q1-code/q1_a_critical_optimal_path.py)
- [Block-size and block-interval analysis](HW3/Q1-code/q1_b_optimal_block_size_and_interval.py)
- [Node-removal analysis](HW3/Q1-code/q1_d_worst_dishonest_node.py)

## Additional reading and presentation materials

- [Selfish mining (PDF)](Selfish-Mining.pdf)
- [WabiSabi (PDF)](WabiSabi.pdf)
- [Tornado Cash presentation (PPTX)](Tornado_Cash_Presentation.pptx)

## Running the experiments

The scripts use Python 3 (Python 3.10+ recommended), with NumPy, pandas and Matplotlib for the data analysis and plotting tasks.

```bash
python -m pip install numpy pandas matplotlib
```

From the repository root, run individual scripts in their expected working directory. For example:

```bash
cd HW1
python Q4-codes/4.py
cd ..
python HW2/Q6.py
python HW3/Q1-code/q1_a_critical_optimal_path.py
```

The mining simulator has individual experiment functions in its main block; select the experiment of interest before running it. Some scripts save figures relative to the working directory. Results from stochastic simulations may vary between runs.

## Scope and attribution

This is a collection of academic exercises by Matin Bagheri, not an independent research publication. Course questions, assigned readings, and other third-party materials remain attributable to their original authors. The scripts use simplified models and should not be treated as security guarantees or production-ready consensus implementations.

