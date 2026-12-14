import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# --------------------------------------------------
# Load CSV
# --------------------------------------------------

df = pd.read_csv("BitcoinTargets.csv")

df.columns = [c.strip() for c in df.columns]

# --------------------------------------------------
# Convert target strings to integers
# --------------------------------------------------

def target_to_int(x):
    x = str(x).strip()

    try:
        # scientific notation
        if "E+" in x or "e+" in x:
            return int(float(x))
    except:
        pass

    # hexadecimal target
    x = x.replace("0x", "")
    return int(x, 16)

df["target_int"] = df["Target"].apply(target_to_int)

# --------------------------------------------------
# Difficulty
# --------------------------------------------------

GENESIS_TARGET = int(
    "00000000ffff0000000000000000000000000000000000000000000000000000",
    16,
)

df["difficulty"] = GENESIS_TARGET / df["target_int"]

# --------------------------------------------------
# Parse timestamps
# --------------------------------------------------

df["Time"] = pd.to_datetime(
    df["Time"],
    format="%d %b %Y, %H:%M:%S"
)

# --------------------------------------------------
# Actual duration of each retarget period
# --------------------------------------------------

df["actual_seconds"] = df["Time"].diff().dt.total_seconds()

EXPECTED_SECONDS = 14 * 24 * 3600       # 2 weeks

# --------------------------------------------------
# Relative hash rate estimate
#
# expected_time / actual_time
# >1 => hash rate increased
# <1 => hash rate decreased
# --------------------------------------------------

df["hashrate_ratio"] = EXPECTED_SECONDS / df["actual_seconds"]

# --------------------------------------------------
# Largest hash-rate drop
# --------------------------------------------------

drop_idx = df["hashrate_ratio"].idxmin()

print("\n" + "="*60)
print("Part A - Largest hash rate drop (based on time taken):")
print("="*30)

print(
    "From block",
    int(df.loc[drop_idx - 1, "Height"]),
    "to",
    int(df.loc[drop_idx, "Height"])
)

print(
    "Hash-rate ratio:",
    df.loc[drop_idx, "hashrate_ratio"]
)

print(
    "Estimated drop:",
    (1 - df.loc[drop_idx, "hashrate_ratio"]) * 100,
    "%"
)



###############################################################################
# --------------------------------------------------
# Part A - Largest hash rate drop based on target increase
# --------------------------------------------------

# Calculate target ratio (next_target / current_target)
df["target_ratio"] = df["target_int"].shift(-1) / df["target_int"]

# Largest increase in target (ratio > 1 means target increased, difficulty dropped)
max_target_increase_idx = df["target_ratio"].idxmax()

# Get the period where target increased the most
period_start_height = int(df.loc[max_target_increase_idx, "Height"])
period_end_height = int(df.loc[max_target_increase_idx + 1, "Height"])

max_target_ratio = df.loc[max_target_increase_idx, "target_ratio"]

# Calculate corresponding difficulty drop
difficulty_before = GENESIS_TARGET / df.loc[max_target_increase_idx, "target_int"]
difficulty_after = GENESIS_TARGET / df.loc[max_target_increase_idx + 1, "target_int"]

hashrate_drop_percent = (1 - difficulty_after / difficulty_before) * 100

print("\n" + "="*30)
print("Part A - Largest hash rate drop (based on target increase):")
print("="*30)
print(f"Period: Block {period_start_height} to {period_end_height}")
print(f"Target increased by factor: {max_target_ratio:.4f}")
print(f"Difficulty dropped from {difficulty_before:.2f} to {difficulty_after:.2f}")
print(f"Hash rate drop: {hashrate_drop_percent:.2f}%")
print(f"This means network lost about {hashrate_drop_percent:.1f}% of its processing power")
###############################################################################

# --------------------------------------------------
# Difficulty of block 68544
# --------------------------------------------------
print("\n" + "="*60)
print("Part B:")
print("="*30)

row = df[df["Height"] == 68544]
prev_row = df[df["Height"] == 66528]  # Previous retarget block

difficulty_68544 = row["difficulty"].iloc[0]
difficulty_66528 = prev_row["difficulty"].iloc[0]

# print the difficulty at prev block
print(f"Difficulty at block 66528 (previous retarget): {difficulty_66528:.2f}")

# print the time between these two blocks (~3days)
time_diff_seconds = row["Time"].iloc[0] - prev_row["Time"].iloc[0]
time_diff_days = time_diff_seconds.total_seconds() / (24 * 3600)
print(f"Time between blocks 66528 and 68544: {time_diff_days:.2f} days (~{time_diff_days * 24:.1f} hours)")

# calculate and print new difficulty
# Expected time for 2016 blocks = 14 days = 1209600 seconds
EXPECTED_SECONDS = 14 * 24 * 3600
actual_seconds = df[df["Height"] == 68544]["actual_seconds"].iloc[0]

# Difficulty adjustment formula
calculated_new_difficulty = difficulty_66528 * (EXPECTED_SECONDS / actual_seconds)
print(f"Calculated new difficulty based on time ratio: {calculated_new_difficulty:.2f}")

# mention the 4x limit
print(f"\nNote: Bitcoin's difficulty adjustment has a 4x limit per retarget period")
print(f"Actual time ratio: {EXPECTED_SECONDS / actual_seconds:.4f}")
print(f"This is not within the 4x limit (0.25 to 4.0) so clamping is needed, and the ratio is set to 4.0")

print(f"\nDifficulty at block 68544 (actual): {difficulty_68544:.2f} == {difficulty_66528:.2f} * 4")
# --------------------------------------------------
# Question (P)
# --------------------------------------------------
print("\n" + "="*60)
print("Part P:")
print("="*30)
latest = df.iloc[-1]

current_difficulty = latest["difficulty"]

remaining_hashrate = 0.70

new_block_time = 10 / remaining_hashrate

days_until_next_retarget = (
    2016 * new_block_time / 60 / 24
)

new_difficulty = current_difficulty * remaining_hashrate

print("Expected days until next retarget:")
print(days_until_next_retarget)

print("Current difficulty:")
print(current_difficulty)

print("Difficulty after retarget:")
print(new_difficulty)
print("\n" + "="*60)

# --------------------------------------------------
# Plot difficulty
# --------------------------------------------------

plt.figure(figsize=(12,6))
plt.plot(df["Height"], df["difficulty"])
plt.yscale("log")
plt.xlabel("Block Height")
plt.ylabel("Difficulty (log scale)")
plt.title("Bitcoin Difficulty History")
plt.grid(True)
plt.show()

# --------------------------------------------------
# Plot estimated hash-rate changes
# --------------------------------------------------

plt.figure(figsize=(12,6))
plt.plot(
    df["Height"],
    df["hashrate_ratio"]
)
plt.axhline(
    1,
    linestyle="--"
)
plt.xlabel("Block Height")
plt.ylabel("Relative Hash Rate")
plt.title("Estimated Relative Hash Rate Between Retargets")
plt.grid(True)
plt.show()