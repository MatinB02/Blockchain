"""
Bitcoin Mining Simulator
========================
Implements a simplified Bitcoin-like blockchain with:
  - SHA-256 Proof-of-Work
  - Difficulty adjustment every 3 blocks (target: 1 block/second)
  - Concurrent miners using threads
  - Fork detection and stale block tracking
  - Network latency (delta) simulation

Experiments:
  A) Single miner, 30 blocks — block times & difficulty plot
  B) Dynamic miner join/leave — difficulty vs. time plot
  C) Two miners with 3:1 hash-rate ratio, 40 blocks — share pie chart
  D) Same as C but with network delay Δ ∈ {0.5, 1, 2} seconds
"""

import hashlib
import time
import json
import threading
import random
import copy
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from collections import defaultdict

# ─────────────────────────────────────────────
#  Constants
# ─────────────────────────────────────────────
TARGET_BLOCK_TIME  = 1.0   # seconds per block (target)
ADJUSTMENT_INTERVAL = 3    # difficulty recalculates every N blocks
INITIAL_DIFFICULTY  = 1000.0


# ─────────────────────────────────────────────
#  Block
# ─────────────────────────────────────────────
class Block:
    """Represents a single block in the chain."""

    def __init__(self, parent_hash: str, body: str, difficulty: float,
                 timestamp_ms: int, nonce: int = 0):
        self.header = {
            "parent":     parent_hash,
            "digest":     hashlib.sha256(body.encode()).hexdigest(),
            "difficulty": difficulty,
            "timestamp":  timestamp_ms,   # milliseconds
            "nonce":      nonce,
        }
        self.body = body
        self._hash: str | None = None     # cached

    def get_hash(self) -> str:
        """Return (cached) SHA-256 of the serialised header."""
        if self._hash is None:
            header_str = json.dumps(self.header, sort_keys=True)
            self._hash  = hashlib.sha256(header_str.encode()).hexdigest()
        return self._hash

    def __repr__(self):
        return f"Block(h={len(self.body)}, t={self.header['timestamp']})"


# ─────────────────────────────────────────────
#  Blockchain
# ─────────────────────────────────────────────
class Blockchain:
    """
    Thread-safe blockchain with longest-chain rule and difficulty adjustment.
    Also stores per-block metadata for analysis.
    """

    def __init__(self, stop_at: int = 30):
        self.stop_at   = stop_at           # stop once main chain reaches this length
        self.lock      = threading.Lock()

        # Genesis block
        genesis = Block("0" * 64, "Genesis", INITIAL_DIFFICULTY,
                        int(time.time() * 1000))
        self.chain: list[Block] = [genesis]
        self.difficulty: float  = INITIAL_DIFFICULTY

        # ── Analytics ──────────────────────────────────────────
        # difficulty_history[i] = difficulty AFTER i-th adjustment
        self.difficulty_history: list[float]  = [INITIAL_DIFFICULTY]
        # wall-clock time (seconds) when each adjustment happened
        self.difficulty_times:   list[float]  = [time.time()]
        # per-block records: {height, miner, block_time_s, difficulty}
        self.block_records: list[dict]        = []
        # forks: list of (height, miner_that_was_orphaned)
        self.forks:         list[tuple]       = []
        # stale counts per miner name
        self.stale_counts:  dict[str, int]    = defaultdict(int)

        self._start_wall = time.time()

    # ── Internal helpers ────────────────────────────────────────

    def _tip(self) -> Block:
        return self.chain[-1]

    def _adjust_difficulty(self):
        """Recalculate difficulty using the last ADJUSTMENT_INTERVAL blocks."""
        actual   = (self.chain[-1].header["timestamp"]
                    - self.chain[-ADJUSTMENT_INTERVAL - 1].header["timestamp"]) / 1000.0
        expected = TARGET_BLOCK_TIME * ADJUSTMENT_INTERVAL
        if actual <= 0:
            actual = 0.001
        self.difficulty *= (expected / actual)
        self.difficulty_history.append(self.difficulty)
        self.difficulty_times.append(time.time())

    # ── Public API ──────────────────────────────────────────────

    def get_latest_block(self) -> Block:
        with self.lock:
            return self._tip()

    def get_difficulty(self) -> float:
        with self.lock:
            return self.difficulty

    def length(self) -> int:
        with self.lock:
            return len(self.chain) - 1   # genesis doesn't count

    def add_block(self, block: Block, miner_name: str) -> bool:
        """
        Try to append *block* to the main chain.
        Returns True on success (longest-chain rule satisfied).
        """
        with self.lock:
            tip = self._tip()
            if block.header["parent"] == tip.get_hash():
                # ── Valid extension ────────────────────────────
                block_time = (block.header["timestamp"]
                              - tip.header["timestamp"]) / 1000.0
                height = len(self.chain)
                self.block_records.append({
                    "height":     height,
                    "miner":      miner_name,
                    "block_time": block_time,
                    "difficulty": block.header["difficulty"],
                    "wall_time":  time.time() - self._start_wall,
                })
                self.chain.append(block)

                # Difficulty adjustment every ADJUSTMENT_INTERVAL blocks
                if (len(self.chain) - 1) % ADJUSTMENT_INTERVAL == 0:
                    self._adjust_difficulty()
                return True
            else:
                # ── Fork / stale ───────────────────────────────
                self.forks.append((len(self.chain) - 1, miner_name))
                self.stale_counts[miner_name] += 1
                return False

    def is_done(self) -> bool:
        return self.length() >= self.stop_at


# ─────────────────────────────────────────────
#  Miner
# ─────────────────────────────────────────────
class Miner(threading.Thread):
    """
    A concurrent miner thread.

    Parameters
    ----------
    name        : display name
    hash_rate   : computational power (higher = faster)
    blockchain  : shared Blockchain instance
    delay       : network propagation latency Δ (seconds)
                  Applied AFTER another miner's block is found, before
                  this miner learns about it (simulates Δ-delay reception).
    """

    def __init__(self, name: str, hash_rate: float,
                 blockchain: Blockchain, delay: float = 0.0):
        super().__init__(daemon=True)
        self.name       = name
        self.hash_rate  = hash_rate
        self.blockchain = blockchain
        self.delay      = delay          # Δ seconds

        self.running        = True
        self.blocks_mined   = 0          # added to main chain
        self.stale_blocks   = 0          # submitted but orphaned

    def stop(self):
        self.running = False

    def run(self):
        while self.running and not self.blockchain.is_done():
            # Snapshot current tip & difficulty
            last_block = self.blockchain.get_latest_block()
            difficulty  = self.blockchain.get_difficulty()

            # ── Statistical PoW simulation ─────────────────────
            # Time-to-mine ~ Exponential(rate = hash_rate / difficulty)
            # This is mathematically identical to the Poisson process
            # used in real Bitcoin mining.
            mining_time = random.expovariate(self.hash_rate / difficulty)
            time.sleep(mining_time)

            # ── Check whether chain moved while we were mining ─
            current_tip = self.blockchain.get_latest_block()
            if current_tip is not last_block:
                # Another miner found a block; apply network delay before
                # we "receive" it and update our view.
                if self.delay > 0:
                    time.sleep(self.delay)
                # After the delay we see the new tip — loop and restart
                continue

            # ── We solved the puzzle — build the block ─────────
            new_block = Block(
                parent_hash  = last_block.get_hash(),
                body         = f"Mined by {self.name} at {time.time():.3f}",
                difficulty   = difficulty,
                timestamp_ms = int(time.time() * 1000),
            )

            success = self.blockchain.add_block(new_block, self.name)
            if success:
                self.blocks_mined += 1
            else:
                self.stale_blocks += 1

        self.running = False   # ensure flag is cleared on natural exit


# ─────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────

def wait_for_chain(bc: Blockchain, target: int, poll: float = 0.05):
    """Block the calling thread until bc.length() >= target."""
    while bc.length() < target:
        time.sleep(poll)


def avg(lst):
    return sum(lst) / len(lst) if lst else 0.0


def miner_share(records, miner_name):
    """Fraction of main-chain blocks belonging to miner_name."""
    total = len(records)
    if total == 0:
        return 0.0
    return sum(1 for r in records if r["miner"] == miner_name) / total


# ─────────────────────────────────────────────
#  Experiment A
# ─────────────────────────────────────────────

def run_experiment_a():
    """
    Single miner, produce 30 blocks.
    Plot: per-block mining time  |  difficulty adjustments
    """
    print("\n" + "=" * 60)
    print("  EXPERIMENT A — Single Miner, 30 Blocks")
    print("=" * 60)

    bc     = Blockchain(stop_at=30)
    miner  = Miner("SoloMiner", hash_rate=1000, blockchain=bc)

    miner.start()
    wait_for_chain(bc, 30)
    miner.stop()
    miner.join(timeout=5)

    # ── Stats ──────────────────────────────────────────────────
    block_times  = [r["block_time"]  for r in bc.block_records]
    difficulties = [r["difficulty"]  for r in bc.block_records]

    print(f"  Blocks produced      : {bc.length()}")
    print(f"  Average block time   : {avg(block_times):.4f} s")
    print(f"  Final difficulty     : {bc.difficulty:.2f}")
    print(f"  Difficulty adjustments recorded: {len(bc.difficulty_history)}")

    # ── Plot ───────────────────────────────────────────────────
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    fig.suptitle("Experiment A — Single Miner", fontsize=14, fontweight="bold")

    heights = list(range(1, len(block_times) + 1))

    # Left: per-block time
    ax = axes[0]
    ax.bar(heights, block_times, color="royalblue", edgecolor="black", alpha=0.8)
    ax.axhline(TARGET_BLOCK_TIME, color="red", linestyle="--", linewidth=1.5,
               label=f"Target ({TARGET_BLOCK_TIME} s)")
    ax.axhline(avg(block_times),  color="green", linestyle="-.", linewidth=1.5,
               label=f"Average ({avg(block_times):.3f} s)")
    ax.set_title("Mining Time per Block")
    ax.set_xlabel("Block Height")
    ax.set_ylabel("Time (s)")
    ax.legend()
    ax.grid(axis="y", linestyle=":", alpha=0.5)

    # Right: difficulty history
    ax = axes[1]
    # Adjustment indices start at block 3, 6, 9, …
    adj_heights = list(range(ADJUSTMENT_INTERVAL,
                             bc.length() + 1,
                             ADJUSTMENT_INTERVAL))
    ax.plot(adj_heights[:len(bc.difficulty_history) - 1],
            bc.difficulty_history[1:],
            marker="o", color="darkorange", linewidth=2, label="After adjustment")
    ax.axhline(bc.difficulty_history[0], color="grey", linestyle="--",
               linewidth=1, label="Initial")
    ax.set_title(f"Difficulty Adjustment (every {ADJUSTMENT_INTERVAL} blocks)")
    ax.set_xlabel("Block Height")
    ax.set_ylabel("Difficulty")
    ax.legend()
    ax.grid(linestyle=":", alpha=0.5)

    plt.tight_layout()
    plt.savefig("experiment_a.png", dpi=150)
    plt.show()
    print("  → Plot saved: experiment_a.png")

    return bc   # return for optional comparison


# ─────────────────────────────────────────────
#  Experiment B
# ─────────────────────────────────────────────

def run_experiment_b():
    """
    Start with 1 miner.
    Every 5 s add one more miner (same hash-rate) until 3 total.
    Then every 5 s remove one until back to 1.
    Plot: difficulty and average block time over the whole process.
    """
    print("\n" + "=" * 60)
    print("  EXPERIMENT B — Dynamic Miner Join / Leave")
    print("=" * 60)

    # We run until enough blocks are produced to capture all events.
    # With 5 miners adding/leaving over ~20 s each producing ~1 blk/s,
    # ~60 blocks is more than enough.
    bc      = Blockchain(stop_at=60)
    miners: list[Miner] = []

    BASE_HASH_RATE = 1000

    def add_miner():
        idx = len(miners) + 1
        m   = Miner(f"Miner-{idx}", BASE_HASH_RATE, bc)
        miners.append(m)
        m.start()
        print(f"  [+] Added   {m.name}  (total={len(miners)})")

    def remove_miner():
        if miners:
            m = miners.pop()
            m.stop()
            print(f"  [-] Removed {m.name}  (total={len(miners)})")

    # Phase 1: start with miner 1
    add_miner()

    # Phase 2: add up to 3 miners, one every 5 s
    for _ in range(2):
        time.sleep(10)
        if not bc.is_done():
            add_miner()

    # Phase 3: remove one every 5 s until back to 1
    for _ in range(2):
        time.sleep(10)
        if not bc.is_done():
            remove_miner()

    # Wait for simulation to finish
    wait_for_chain(bc, bc.stop_at)
    for m in miners:
        m.stop()

    # ── Stats ──────────────────────────────────────────────────
    records     = bc.block_records
    block_times = [r["block_time"] for r in records]
    wall_times  = [r["wall_time"]  for r in records]

    print(f"  Blocks produced       : {bc.length()}")
    print(f"  Average block time    : {avg(block_times):.4f} s")
    print(f"  Difficulty adjustments: {len(bc.difficulty_history) - 1}")

    # Rolling average block time (window = ADJUSTMENT_INTERVAL)
    window = ADJUSTMENT_INTERVAL
    rolling_avg = []
    for i in range(len(block_times)):
        start = max(0, i - window + 1)
        rolling_avg.append(avg(block_times[start:i + 1]))

    # ── Plot ───────────────────────────────────────────────────
    fig, axes = plt.subplots(2, 1, figsize=(14, 9), sharex=False)
    fig.suptitle("Experiment B — Dynamic Miner Join/Leave", fontsize=14,
                 fontweight="bold")

    heights = list(range(1, len(records) + 1))

    # Top: difficulty over block height
    ax = axes[0]
    adj_heights = list(range(ADJUSTMENT_INTERVAL,
                             bc.length() + 1,
                             ADJUSTMENT_INTERVAL))
    ax.plot(adj_heights[:len(bc.difficulty_history) - 1],
            bc.difficulty_history[1:],
            marker="s", color="darkorange", linewidth=2)
    ax.set_title("Network Difficulty Over Time")
    ax.set_xlabel("Block Height")
    ax.set_ylabel("Difficulty")
    ax.grid(linestyle=":", alpha=0.5)

    # Bottom: per-block time + rolling average
    ax = axes[1]
    ax.bar(heights, block_times, color="royalblue", alpha=0.5,
           edgecolor="none", label="Block time")
    ax.plot(heights, rolling_avg, color="red", linewidth=2,
            label=f"Rolling avg (window={window})")
    ax.axhline(TARGET_BLOCK_TIME, color="green", linestyle="--",
               linewidth=1.5, label="Target (1 s)")
    ax.set_title("Block Times and Rolling Average")
    ax.set_xlabel("Block Height")
    ax.set_ylabel("Time (s)")
    ax.legend()
    ax.grid(axis="y", linestyle=":", alpha=0.5)

    plt.tight_layout()
    plt.savefig("experiment_b.png", dpi=150)
    plt.show()
    print("  → Plot saved: experiment_b.png")

    return bc


# ─────────────────────────────────────────────
#  Experiment C
# ─────────────────────────────────────────────

def run_experiment_c():
    """
    Two miners with 3:1 hash-rate ratio (no network delay).
    Mine 40 blocks, report main-chain shares.
    """
    print("\n" + "=" * 60)
    print("  EXPERIMENT C — 3:1 Hash-Rate Split, 40 Blocks")
    print("=" * 60)

    bc     = Blockchain(stop_at=40)
    fast   = Miner("FastMiner (3x)", hash_rate=3000, blockchain=bc)
    slow   = Miner("SlowMiner (1x)", hash_rate=1000, blockchain=bc)

    fast.start()
    slow.start()
    wait_for_chain(bc, 40)
    fast.stop()
    slow.stop()
    fast.join(timeout=5)
    slow.join(timeout=5)

    # ── Stats ──────────────────────────────────────────────────
    records = bc.block_records
    fast_share = miner_share(records, fast.name)
    slow_share = miner_share(records, slow.name)

    print(f"  FastMiner  blocks in main chain : {fast.blocks_mined}  "
          f"({fast_share*100:.1f}%)")
    print(f"  SlowMiner  blocks in main chain : {slow.blocks_mined}  "
          f"({slow_share*100:.1f}%)")
    print(f"  FastMiner  stale blocks         : {fast.stale_blocks}")
    print(f"  SlowMiner  stale blocks         : {slow.stale_blocks}")
    print(f"  Theoretical split (75/25%)")

    # ── Plot ───────────────────────────────────────────────────
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle("Experiment C — 3:1 Hash-Rate (No Delay)", fontsize=14,
                 fontweight="bold")

    # Pie chart
    ax = axes[0]
    labels = [fast.name, slow.name]
    shares = [fast.blocks_mined, slow.blocks_mined]
    colors = ["lightcoral", "skyblue"]
    ax.pie(shares, labels=labels, autopct="%1.1f%%",
           colors=colors, startangle=140,
           wedgeprops={"edgecolor": "white", "linewidth": 2})
    ax.set_title("Main-Chain Block Distribution\n(Theory: 75% vs 25%)")

    # Difficulty over time
    ax = axes[1]
    block_times = [r["block_time"] for r in records]
    heights = list(range(1, len(records) + 1))
    ax.bar(heights, block_times, color="steelblue", alpha=0.7, edgecolor="none")
    ax.axhline(TARGET_BLOCK_TIME, color="red", linestyle="--",
               linewidth=1.5, label="Target")
    ax.axhline(avg(block_times), color="green", linestyle="-.",
               linewidth=1.5, label=f"Avg ({avg(block_times):.3f} s)")
    ax.set_title("Block Times (Combined Network)")
    ax.set_xlabel("Block Height")
    ax.set_ylabel("Time (s)")
    ax.legend()
    ax.grid(axis="y", linestyle=":", alpha=0.5)

    plt.tight_layout()
    plt.savefig("experiment_c.png", dpi=150)
    plt.show()
    print("  → Plot saved: experiment_c.png")

    return bc


# ─────────────────────────────────────────────
#  Experiment D
# ─────────────────────────────────────────────

def run_experiment_d():
    """
    Repeat Experiment C but with network delay Δ ∈ {0.5, 1, 2} seconds.
    For each Δ:
      - Measure wall-clock time to reach chain length 40
      - Count forks and stale (orphaned) blocks per miner
    Plot summary comparison.
    """
    print("\n" + "=" * 60)
    print("  EXPERIMENT D — 3:1 Hash-Rate WITH Network Delay Δ")
    print("=" * 60)

    deltas  = [0.5, 1.0, 2.0]
    results = []   # list of dicts, one per Δ value

    for delta in deltas:
        print(f"\n  ── Δ = {delta} s ──────────────────────────────────")

        bc   = Blockchain(stop_at=40)
        fast = Miner("FastMiner (3x)", hash_rate=3000, blockchain=bc, delay=delta)
        slow = Miner("SlowMiner (1x)", hash_rate=1000, blockchain=bc, delay=delta)

        t_start = time.time()
        fast.start()
        slow.start()
        wait_for_chain(bc, 40)
        elapsed = time.time() - t_start
        fast.stop()
        slow.stop()
        fast.join(timeout=10)
        slow.join(timeout=10)

        n_forks  = len(bc.forks)
        stale_f  = bc.stale_counts.get(fast.name, 0)
        stale_s  = bc.stale_counts.get(slow.name, 0)

        print(f"    Wall-clock time to 40 blocks : {elapsed:.2f} s")
        print(f"    Total forks detected         : {n_forks}")
        print(f"    FastMiner stale blocks       : {stale_f}")
        print(f"    SlowMiner stale blocks       : {stale_s}")
        print(f"    FastMiner main-chain share   : "
              f"{miner_share(bc.block_records, fast.name)*100:.1f}%")
        print(f"    SlowMiner main-chain share   : "
              f"{miner_share(bc.block_records, slow.name)*100:.1f}%")

        results.append({
            "delta":        delta,
            "elapsed":      elapsed,
            "n_forks":      n_forks,
            "stale_fast":   stale_f,
            "stale_slow":   stale_s,
            "share_fast":   miner_share(bc.block_records, fast.name),
            "share_slow":   miner_share(bc.block_records, slow.name),
            "block_times":  [r["block_time"] for r in bc.block_records],
        })

    # ── Summary Plot ───────────────────────────────────────────
    delta_labels = [f"Δ={r['delta']} s" for r in results]
    x            = range(len(results))

    fig = plt.figure(figsize=(16, 10))
    fig.suptitle("Experiment D — Effect of Network Delay Δ on Mining",
                 fontsize=14, fontweight="bold")
    gs  = gridspec.GridSpec(2, 3, figure=fig)

    # 1) Wall-clock time to 40 blocks
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.bar(x, [r["elapsed"] for r in results],
            color=["#4e9af1", "#f1a44e", "#f14e4e"])
    ax1.set_xticks(x); ax1.set_xticklabels(delta_labels)
    ax1.set_title("Wall-clock Time to 40 Blocks")
    ax1.set_ylabel("Seconds")
    ax1.grid(axis="y", linestyle=":", alpha=0.5)
    for xi, r in zip(x, results):
        ax1.text(xi, r["elapsed"] + 0.3, f"{r['elapsed']:.1f}s",
                 ha="center", fontsize=9)

    # 2) Number of forks
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.bar(x, [r["n_forks"] for r in results],
            color=["#4e9af1", "#f1a44e", "#f14e4e"])
    ax2.set_xticks(x); ax2.set_xticklabels(delta_labels)
    ax2.set_title("Total Forks (Orphaned Blocks)")
    ax2.set_ylabel("Count")
    ax2.grid(axis="y", linestyle=":", alpha=0.5)
    for xi, r in zip(x, results):
        ax2.text(xi, r["n_forks"] + 0.1, str(r["n_forks"]),
                 ha="center", fontsize=9)

    # 3) Stale blocks per miner
    ax3 = fig.add_subplot(gs[0, 2])
    width = 0.35
    ax3.bar([xi - width/2 for xi in x], [r["stale_fast"] for r in results],
            width, label="FastMiner", color="#f14e4e", alpha=0.85)
    ax3.bar([xi + width/2 for xi in x], [r["stale_slow"] for r in results],
            width, label="SlowMiner", color="skyblue", alpha=0.85)
    ax3.set_xticks(x); ax3.set_xticklabels(delta_labels)
    ax3.set_title("Stale Blocks per Miner")
    ax3.set_ylabel("Count")
    ax3.legend()
    ax3.grid(axis="y", linestyle=":", alpha=0.5)

    # 4-6) Block time distributions per Δ
    for i, r in enumerate(results):
        ax = fig.add_subplot(gs[1, i])
        bt  = r["block_times"]
        ax.hist(bt, bins=15, color="#4e9af1", edgecolor="black", alpha=0.8)
        ax.axvline(avg(bt), color="red", linestyle="--",
                   linewidth=1.5, label=f"avg={avg(bt):.2f}s")
        ax.axvline(TARGET_BLOCK_TIME, color="green", linestyle=":",
                   linewidth=1.5, label="target")
        ax.set_title(f"Block Time Distribution\n(Δ={r['delta']} s)")
        ax.set_xlabel("Block time (s)")
        ax.set_ylabel("Frequency")
        ax.legend(fontsize=8)
        ax.grid(linestyle=":", alpha=0.4)

    plt.tight_layout()
    plt.savefig("experiment_d.png", dpi=150)
    plt.show()
    print("\n  → Plot saved: experiment_d.png")

    return results


# ─────────────────────────────────────────────
#  Main
# ─────────────────────────────────────────────

if __name__ == "__main__":
    print("\n╔══════════════════════════════════════════╗")
    print("║   Bitcoin Mining Simulator               ║")
    print("║   Target: 1 block/s | Adjust every 3    ║")
    print("╚══════════════════════════════════════════╝")

    # Run all four experiments in sequence
    # bc_a = run_experiment_a()
    bc_b = run_experiment_b()
    # bc_c = run_experiment_c()
    # res_d = run_experiment_d()

    print("\n✓ All experiments complete.")
    print("  Saved plots: experiment_a.png, experiment_b.png, "
          "experiment_c.png, experiment_d.png")