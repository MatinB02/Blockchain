import hashlib
import time
import json
import threading
import random
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec

# ─────────────────────────────────────────────
#  Enhanced Block Class
# ─────────────────────────────────────────────
class Block:
    """Represents a single block in a branching block tree."""

    def __init__(self, parent_hash: str, body: str, difficulty: float,
                 timestamp_ms: int, nonce: int = 0, miner: str = "", 
                 height: int = 0, discovery_wall: float = 0.0):
        self.header = {
            "parent":     parent_hash,
            "digest":     hashlib.sha256(body.encode()).hexdigest(),
            "difficulty": difficulty,
            "timestamp":  timestamp_ms,   # Simulation internal time (ms)
            "nonce":      nonce,
        }
        self.body = body
        self.miner = miner
        self.height = height
        self.discovery_wall = discovery_wall  # True real-world wall clock time found
        self._hash = None

    def get_hash(self) -> str:
        if self._hash is None:
            header_str = json.dumps(self.header, sort_keys=True)
            self._hash = hashlib.sha256(header_str.encode()).hexdigest()
        return self._hash

    def __repr__(self):
        return f"Block(h={self.height}, miner={self.miner}, hash={self.get_hash()[:8]})"


# ─────────────────────────────────────────────
#  Thread-Safe Block-Tree Blockchain
# ─────────────────────────────────────────────
class Blockchain:
    """
    Simulates a real decentralized blockchain. Tracks all blocks submitted 
    by forks, enforcing the longest-chain rule globally and locally.
    """

    def __init__(self, stop_at: int = 40):
        self.stop_at = stop_at
        self.lock = threading.Lock()

        # Create Genesis Block
        now_wall = time.time()
        genesis = Block(
            parent_hash="0" * 64, body="Genesis", difficulty=1000.0,
            timestamp_ms=int(now_wall * 1000), miner="Genesis", 
            height=0, discovery_wall=now_wall
        )
        
        self.chain = [genesis]         # The canonical globally longest chain
        self.all_blocks = [genesis]    # The full block tree tracking forks
        self.difficulty = 1000.0

        # Analytics
        self.difficulty_history = [1000.0]
        self.block_records = []
        self._start_wall = now_wall

    def get_latest_block_for_miner(self, miner_name: str, delay: float) -> Block:
        """
        Returns the tip of the longest chain visible to a specific miner 
        taking network latency (delay) into account.
        """
        with self.lock:
            now = time.time()
            # بلاک در صورتی قابل مشاهده است که توسط خود ماینر استخراج شده باشد، 
            # یا بلاک جنسیس (ارتفاع صفر) باشد، یا زمان تأخیر انتشار آن در شبکه گذشته باشد.
            visible_blocks = [
                b for b in self.all_blocks
                if b.miner == miner_name or b.height == 0 or (now >= b.discovery_wall + delay)
            ]
            # Longest-chain rule: find block with max height. Tie breaker: earliest discovered (first-seen)
            return max(visible_blocks, key=lambda b: (b.height, -b.discovery_wall))
        
    def add_block(self, block: Block):
        """Appends a block to the tree and updates the canonical main chain if it's longer."""
        with self.lock:
            self.all_blocks.append(block)
            
            # Find the absolute longest chain tip across the entire block tree
            global_tip = max(self.all_blocks, key=lambda b: b.height)
            
            # If this block creates a strictly longer chain than our current main chain view
            if global_tip.height > len(self.chain) - 1:
                # Reconstruct the main chain line by traversing parents backwards
                new_chain = []
                curr = global_tip
                while curr:
                    new_chain.append(curr)
                    if curr.header["parent"] == "0" * 64:
                        break
                    parents = [b for b in self.all_blocks if b.get_hash() == curr.header["parent"]]
                    curr = parents[0] if parents else None
                
                self.chain = new_chain[::-1]
                
                # Log analytics for the block that extended the main chain
                parent = self.chain[-2] if len(self.chain) > 1 else self.chain[-1]
                block_time = (block.header["timestamp"] - parent.header["timestamp"]) / 1000.0
                
                self.block_records.append({
                    "height": block.height,
                    "miner": block.miner,
                    "block_time": block_time,
                    "difficulty": block.header["difficulty"],
                    "wall_time": time.time() - self._start_wall,
                })

                # Difficulty adjustment every 3 blocks based on the main chain
                if (len(self.chain) - 1) % 3 == 0:
                    actual = (self.chain[-1].header["timestamp"] - self.chain[-4].header["timestamp"]) / 1000.0
                    expected = 1.0 * 3
                    if actual <= 0: actual = 0.001
                    self.difficulty *= (expected / actual)
                    self.difficulty_history.append(self.difficulty)

    def length(self) -> int:
        with self.lock:
            return len(self.chain) - 1

    def is_done(self) -> bool:
        return self.length() >= self.stop_at


# ─────────────────────────────────────────────
#  Latency-Aware Miner Class
# ─────────────────────────────────────────────
class Miner(threading.Thread):
    def __init__(self, name: str, hash_rate: float, blockchain: Blockchain, delay: float = 0.0):
        super().__init__(daemon=True)
        self.name = name
        self.hash_rate = hash_rate
        self.blockchain = blockchain
        self.delay = delay
        self.running = True

    def stop(self):
        self.running = False

    def run(self):
        while self.running and not self.blockchain.is_done():
            # Get the tip that THIS miner can currently see given its network latency
            last_block = self.blockchain.get_latest_block_for_miner(self.name, self.delay)
            difficulty = self.blockchain.difficulty
            
            # PoW Poisson distribution time calculation
            mining_time = random.expovariate(self.hash_rate / difficulty)
            time.sleep(mining_time)
            
            # Check if our visible tip shifted while we were busy hashing
            current_tip = self.blockchain.get_latest_block_for_miner(self.name, self.delay)
            if current_tip.get_hash() != last_block.get_hash():
                continue # A better block reached us; drop stale work and track the new tip
                
            # Solved! Build the block pointing to our delayed parent choice
            new_block = Block(
                parent_hash=last_block.get_hash(),
                body=f"Mined by {self.name}",
                difficulty=difficulty,
                timestamp_ms=int(time.time() * 1000),
                miner=self.name,
                height=last_block.height + 1,
                discovery_wall=time.time()
            )
            
            self.blockchain.add_block(new_block)


# ─────────────────────────────────────────────
#  Corrected Experiment D Runner
# ─────────────────────────────────────────────
def run_experiment_d():
    print("\n" + "=" * 60)
    print("  EXPERIMENT D — 3:1 Hash-Rate WITH Network Delay Δ")
    print("=" * 60)

    deltas = [0.5, 1.0, 2.0]
    results = []

    for delta in deltas:
        print(f"\n  ── Δ = {delta} s ──────────────────────────────────")

        bc = Blockchain(stop_at=40)
        fast = Miner("FastMiner (3x)", hash_rate=3000, blockchain=bc, delay=delta)
        slow = Miner("SlowMiner (1x)", hash_rate=1000, blockchain=bc, delay=delta)

        t_start = time.time()
        fast.start()
        slow.start()
        
        while bc.length() < 40:
            time.sleep(0.05)
            
        elapsed = time.time() - t_start
        fast.stop(); slow.stop()
        fast.join(timeout=2); slow.join(timeout=2)

        # Calculate exact forks and stale blocks at the end of the run
        main_chain_hashes = {b.get_hash() for b in bc.chain}
        stale_blocks = [b for b in bc.all_blocks if b.get_hash() not in main_chain_hashes]
        
        n_forks = len(stale_blocks)
        stale_f = sum(1 for b in stale_blocks if b.miner == fast.name)
        stale_s = sum(1 for b in stale_blocks if b.miner == slow.name)
        
        total_main_blocks = len(bc.block_records)
        fast_main = sum(1 for r in bc.block_records if r["miner"] == fast.name)
        slow_main = sum(1 for r in bc.block_records if r["miner"] == slow.name)

        share_fast = fast_main / total_main_blocks if total_main_blocks else 0
        share_slow = slow_main / total_main_blocks if total_main_blocks else 0

        print(f"    Wall-clock time to 40 blocks : {elapsed:.2f} s")
        print(f"    Total forks/stale blocks     : {n_forks}")
        print(f"    FastMiner stale blocks       : {stale_f}")
        print(f"    SlowMiner stale blocks       : {stale_s}")
        print(f"    FastMiner main-chain share   : {share_fast*100:.1f}%")
        print(f"    SlowMiner main-chain share   : {share_slow*100:.1f}%")

        results.append({
            "delta": delta, "elapsed": elapsed, "n_forks": n_forks,
            "stale_fast": stale_f, "stale_slow": stale_s,
            "share_fast": share_fast, "share_slow": share_slow,
            "block_times": [r["block_time"] for r in bc.block_records],
        })

    # ── Summary Plotting ───────────────────────────────────────
    delta_labels = [f"Δ={r['delta']} s" for r in results]
    x = range(len(results))

    fig = plt.figure(figsize=(16, 10))
    fig.suptitle("Experiment D — Effect of Network Delay Δ on Mining", fontsize=14, fontweight="bold")
    gs = gridspec.GridSpec(2, 3, figure=fig)

    ax1 = fig.add_subplot(gs[0, 0])
    ax1.bar(x, [r["elapsed"] for r in results], color=["#4e9af1", "#f1a44e", "#f14e4e"])
    ax1.set_xticks(x); ax1.set_xticklabels(delta_labels)
    ax1.set_title("Wall-clock Time to 40 Blocks")
    ax1.set_ylabel("Seconds")
    ax1.grid(axis="y", linestyle=":", alpha=0.5)

    ax2 = fig.add_subplot(gs[0, 1])
    ax2.bar(x, [r["n_forks"] for r in results], color=["#4e9af1", "#f1a44e", "#f14e4e"])
    ax2.set_xticks(x); ax2.set_xticklabels(delta_labels)
    ax2.set_title("Total Forks (Orphaned Blocks)")
    ax2.set_ylabel("Count")
    ax2.grid(axis="y", linestyle=":", alpha=0.5)

    ax3 = fig.add_subplot(gs[0, 2])
    width = 0.35
    ax3.bar([xi - width/2 for xi in x], [r["stale_fast"] for r in results], width, label="FastMiner", color="#f14e4e", alpha=0.85)
    ax3.bar([xi + width/2 for xi in x], [r["stale_slow"] for r in results], width, label="SlowMiner", color="skyblue", alpha=0.85)
    ax3.set_xticks(x); ax3.set_xticklabels(delta_labels)
    ax3.set_title("Stale Blocks per Miner")
    ax3.set_ylabel("Count")
    ax3.legend()
    ax3.grid(axis="y", linestyle=":", alpha=0.5)

    for i, r in enumerate(results):
        ax = fig.add_subplot(gs[1, i])
        bt = r["block_times"]
        ax.hist(bt, bins=15, color="#4e9af1", edgecolor="black", alpha=0.8)
        ax.set_title(f"Block Time Distribution\n(Δ={r['delta']} s)")
        ax.set_xlabel("Block time (s)")
        ax.set_ylabel("Frequency")
        ax.grid(linestyle=":", alpha=0.4)

    plt.tight_layout()
    plt.savefig("experiment_d.png", dpi=150)
    plt.show()
    print("\n  → Plot saved: experiment_d.png")
    return results


if __name__ == "__main__":
    print("\n╔══════════════════════════════════════════╗")
    print("║   Bitcoin Mining Simulator               ║")
    print("║   Target: 1 block/s | Adjust every 3    ║")
    print("╚══════════════════════════════════════════╝")

    # Run all four experiments in sequence
    # bc_a = run_experiment_a()
    bc_b = run_experiment_d()
    # bc_c = run_experiment_c()
    # res_d = run_experiment_d()

    print("\n✓ All experiments complete.")
    print("  Saved plots: experiment_a.png, experiment_b.png, "
          "experiment_c.png, experiment_d.png")