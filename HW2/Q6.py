import random
import pandas as pd
import matplotlib.pyplot as plt

# Initial settings based on the problem statement
ALPHA = 0.35  # Attacker's hash power share (35%)
GAMMA_VALUES = [0.10, 0.35]  # Realistic fractions of honest miners mining on the attacker's block during a tie
R_VALUES = [3, 6, 12, 24, 48]  # Different difficulty adjustment intervals
MIN_MAIN_CHAIN_BLOCKS = 500  # Minimum number of main chain blocks before ending the simulation
BLOCK_EXPECTED_TIME = 10.0  # Expected average time to generate each block (e.g., 10 minutes)
NUM_TRIALS = 20  # Number of repeated runs per (gamma, R) condition, averaged for stable results


def run_selfish_mining_simulation(alpha, gamma, R, max_blocks):
    """
    Simulates the selfish mining process based on the Eyal and Sirer model,
    while considering the difficulty adjustment interval R.
    """
    # Simulation statistics
    main_chain_honest_blocks = 0
    main_chain_selfish_blocks = 0
    total_orphaned_blocks = 0
    total_forks = 0
    total_simulated_time = 0.0

    # Network difficulty variables
    current_difficulty = 1.0
    blocks_in_current_epoch = 0
    epoch_start_time = 0.0

    # State of the attacker's private chain (lead length)
    # 0 means synchronized with the public chain; positive values indicate the private lead
    private_branch_len = 0

    while (main_chain_honest_blocks + main_chain_selfish_blocks) < max_blocks:
        # Mining rates based on the current difficulty
        # Higher difficulty increases block generation time, lower difficulty decreases it
        lambda_honest = (1.0 - ALPHA) / (BLOCK_EXPECTED_TIME * current_difficulty)
        lambda_selfish = ALPHA / (BLOCK_EXPECTED_TIME * current_difficulty)
        total_rate = lambda_honest + lambda_selfish

        # Sample the time until the next mining event using an exponential distribution
        time_elapsed = random.expovariate(total_rate)
        total_simulated_time += time_elapsed

        # Determine who finds the next block
        is_attacker = random.random() < alpha

        if is_attacker:
            # The attacker finds a new block and keeps it private
            private_branch_len += 1
        else:
            # The honest network finds a new block
            if private_branch_len == 0:
                # State 0: no private lead exists, so the honest block is directly added to the main chain
                main_chain_honest_blocks += 1
                blocks_in_current_epoch += 1

            elif private_branch_len == 1:
                # State 1: the attacker is one block ahead.
                # A tie occurs when the honest network finds a competing block.
                total_forks += 1
                # The honest network publishes its block and the attacker reveals the hidden block.
                # The next block determines the winner of the race.
                private_branch_len = -1  # Tie state indicator

            elif private_branch_len == -1:
                # Honest miners find the next block during the tie
                total_orphaned_blocks += 1  # The attacker's competing block becomes orphaned
                if random.random() < gamma:
                    # With probability gamma, the block extends the attacker's branch
                    main_chain_selfish_blocks += 1
                    main_chain_honest_blocks += 1
                    blocks_in_current_epoch += 2
                else:
                    # Otherwise, both accepted blocks belong to the honest miners
                    main_chain_honest_blocks += 2
                    blocks_in_current_epoch += 2
                private_branch_len = 0

            elif private_branch_len == 2:
                # State 2: the attacker is two blocks ahead and the honest network finds one block.
                # The attacker reveals the entire private chain, replacing the honest block.
                main_chain_selfish_blocks += 2
                total_orphaned_blocks += 1  # Honest block becomes orphaned
                blocks_in_current_epoch += 2
                private_branch_len = 0

            elif private_branch_len > 2:
                # State >2: the attacker has a comfortable lead.
                # Reveal one private block while keeping the remaining lead.
                main_chain_selfish_blocks += 1
                total_orphaned_blocks += 1  # Honest block becomes orphaned
                blocks_in_current_epoch += 1
                private_branch_len -= 1

        # Handle the tie state if the attacker finds the next block
        if private_branch_len == -1 and is_attacker:
            # The attacker extends its own branch and wins the race
            main_chain_selfish_blocks += 2
            total_orphaned_blocks += 1  # Honest block becomes orphaned
            blocks_in_current_epoch += 2
            private_branch_len = 0

        # Difficulty adjustment after every R blocks added to the main chain
        if blocks_in_current_epoch >= R:
            actual_epoch_duration = total_simulated_time - epoch_start_time
            expected_epoch_duration = R * BLOCK_EXPECTED_TIME

            # Adjust difficulty according to the elapsed time
            difficulty_adjustment = expected_epoch_duration / actual_epoch_duration
            current_difficulty *= difficulty_adjustment

            # Reset epoch variables
            blocks_in_current_epoch = 0
            epoch_start_time = total_simulated_time

    # Compute the required performance metrics
    total_main_blocks = main_chain_honest_blocks + main_chain_selfish_blocks
    avg_block_time = total_simulated_time / total_main_blocks
    attacker_relative_revenue = main_chain_selfish_blocks / total_main_blocks
    chain_quality = main_chain_honest_blocks / total_main_blocks
    total_mined_blocks = total_main_blocks + total_orphaned_blocks
    waste_rate = total_orphaned_blocks / total_mined_blocks if total_mined_blocks > 0 else 0

    return {
        "Avg Block Time": avg_block_time,
        "Attacker Share": attacker_relative_revenue,
        "Chain Quality": chain_quality,
        "Forks Count": total_forks,
        "Orphaned Blocks": total_orphaned_blocks,
        "Waste Rate": waste_rate
    }


def run_averaged_simulation(alpha, gamma, R, max_blocks, num_trials):
    """
    Runs the simulation num_trials times for a given (gamma, R) condition
    and returns the mean of each metric across trials.
    """
    trial_results = []
    for _ in range(num_trials):
        trial_results.append(run_selfish_mining_simulation(alpha, gamma, R, max_blocks))

    df_trials = pd.DataFrame(trial_results)
    mean_result = df_trials.mean().to_dict()
    return mean_result


# Run the simulation for each gamma value and each R value,
# averaging over NUM_TRIALS repeated runs per condition
simulation_results = []
for gamma_val in GAMMA_VALUES:
    for r_val in R_VALUES:
        res = run_averaged_simulation(ALPHA, gamma_val, r_val, MIN_MAIN_CHAIN_BLOCKS, NUM_TRIALS)
        res["Gamma"] = gamma_val
        res["R Value"] = r_val
        simulation_results.append(res)

# Convert results into a Pandas DataFrame for organized presentation
df_results = pd.DataFrame(simulation_results)
df_results = df_results[["Gamma", "R Value", "Avg Block Time", "Attacker Share", "Chain Quality", "Forks Count", "Orphaned Blocks", "Waste Rate"]]

print(f"\n=== Selfish Mining Simulation Results (mean of {NUM_TRIALS} trials per condition) ===")
print(df_results.to_string(index=False))


# --- Plot the required simulation results ---
# One color per gamma, so both gamma values can be compared on the same axes
gamma_colors = {GAMMA_VALUES[0]: 'tab:red', GAMMA_VALUES[1]: 'tab:blue'}
gamma_colors_alt = {GAMMA_VALUES[0]: 'tab:orange', GAMMA_VALUES[1]: 'tab:green'}

plt.figure(figsize=(14, 10))

# 1. Attacker revenue and chain quality versus R (both gamma values overlaid)
plt.subplot(2, 2, 1)
for gamma_val in GAMMA_VALUES:
    subset = df_results[df_results["Gamma"] == gamma_val]
    plt.plot(subset["R Value"], subset["Attacker Share"], marker='o',
             color=gamma_colors[gamma_val], label=f'Attacker Share (γ={gamma_val})')
    plt.plot(subset["R Value"], subset["Chain Quality"], marker='s', linestyle='--',
             color=gamma_colors[gamma_val], label=f'Chain Quality (γ={gamma_val})')
plt.title("Attacker Revenue & Chain Quality vs R")
plt.xlabel("Difficulty Adjustment Interval (R)")
plt.ylabel("Ratio")
plt.grid(True)
plt.legend(fontsize=8)

# 2. Average block generation time versus R
plt.subplot(2, 2, 2)
for gamma_val in GAMMA_VALUES:
    subset = df_results[df_results["Gamma"] == gamma_val]
    plt.plot(subset["R Value"], subset["Avg Block Time"], marker='^',
             color=gamma_colors[gamma_val], label=f'Avg Block Time (γ={gamma_val})')
plt.axhline(y=BLOCK_EXPECTED_TIME, color='gray', linestyle='--', label='Target Expected Time (10.0)')
plt.title("Average Block Production Time vs R")
plt.xlabel("Difficulty Adjustment Interval (R)")
plt.ylabel("Time (Minutes/Units)")
plt.grid(True)
plt.legend(fontsize=8)

# 3. Number of forks and orphaned blocks versus R
plt.subplot(2, 2, 3)
width = 0.9
offset = 1.1
for i, gamma_val in enumerate(GAMMA_VALUES):
    subset = df_results[df_results["Gamma"] == gamma_val]
    shift = (-1) ** i * offset
    plt.bar(subset["R Value"] + shift - width/2, subset["Forks Count"], width=width,
            color=gamma_colors[gamma_val], label=f'Forks (γ={gamma_val})')
    plt.bar(subset["R Value"] + shift + width/2, subset["Orphaned Blocks"], width=width,
            color=gamma_colors_alt[gamma_val], label=f'Orphaned (γ={gamma_val})')
plt.title("Forks & Orphaned Blocks Counts")
plt.xlabel("Difficulty Adjustment Interval (R)")
plt.ylabel("Count")
plt.grid(True)
plt.legend(fontsize=7)

# 4. Network power waste rate versus R
plt.subplot(2, 2, 4)
for gamma_val in GAMMA_VALUES:
    subset = df_results[df_results["Gamma"] == gamma_val]
    plt.plot(subset["R Value"], subset["Waste Rate"], marker='d',
             color=gamma_colors[gamma_val], label=f'Waste Rate (γ={gamma_val})')
plt.title("Network Power Waste Rate vs R")
plt.xlabel("Difficulty Adjustment Interval (R)")
plt.ylabel("Waste Ratio")
plt.grid(True)
plt.legend(fontsize=8)

plt.tight_layout()
plt.savefig("selfish_mining_results.png", dpi=150)
plt.show()