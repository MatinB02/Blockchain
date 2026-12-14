import pandas as pd

def hex_to_int(hex_str):
    """Convert hex string to integer for comparison"""
    try:
        if isinstance(hex_str, str):
            hex_str = hex_str.strip()
            if hex_str.startswith('0x'):
                return int(hex_str, 16)
            else:
                return int(hex_str, 16)
        else:
            return int(hex_str)
    except:
        return None

def check_for_increases(df, column_name='Target'):
    """
    Check if values ever increase (equal or decreasing is fine)
    Returns True if NO increases found (all values are decreasing or equal)
    """
    # Extract and convert hex values to integers
    values = []
    original_values = []
    
    for val in df[column_name].values:
        original_values.append(val)
        int_val = hex_to_int(val)
        values.append(int_val)
    
    # Find any increases (where current value < next value)
    increases = []
    for i in range(len(values)-1):
        if values[i] is not None and values[i+1] is not None:
            if values[i] < values[i+1]:  # This is an increase
                increases.append((i, original_values[i], values[i], i+1, original_values[i+1], values[i+1]))
    
    # Check if any increases exist
    has_increases = len(increases) > 0
    
    return {
        'has_increases': has_increases,
        'increases': increases,
        'total_rows': len(values),
        'decreases_count': sum(1 for i in range(len(values)-1) if values[i] is not None and values[i+1] is not None and values[i] > values[i+1]),
        'equal_count': sum(1 for i in range(len(values)-1) if values[i] is not None and values[i+1] is not None and values[i] == values[i+1]),
        'increase_count': len(increases),
        'values_int': values,
        'values_original': original_values
    }

# Try different possible filenames
possible_filenames = ['BitcoinTargets.csv', 'csv.BitcoinTarget', 'BitcoinTarget.csv']
df = None

for filename in possible_filenames:
    try:
        df = pd.read_csv(filename)
        print(f"Successfully loaded: {filename}")
        break
    except FileNotFoundError:
        continue
    except Exception as e:
        print(f"Error loading {filename}: {e}")

if df is None:
    # Let user specify the filename
    print("\nCould not find the file. Available files in directory:")
    import os
    for file in os.listdir('.'):
        if file.endswith('.csv'):
            print(f"  - {file}")
    
    filename = input("\nPlease enter the correct filename: ")
    try:
        df = pd.read_csv(filename)
    except Exception as e:
        print(f"Error: {e}")
        exit(1)

# Continue with analysis
print("\n=== CSV File Info ===")
print(f"Shape: {df.shape}")
print(f"Columns: {df.columns.tolist()}")

# Check if 'Target' column exists (exact match)
if 'Target' not in df.columns:
    print(f"\nError: 'Target' column not found. Available columns: {df.columns.tolist()}")
    print("\nTrying case-insensitive search...")
    target_column = None
    for col in df.columns:
        if col.lower() == 'target':
            target_column = col
            print(f"Found column: '{col}'")
            break
    
    if target_column is None:
        exit(1)
    else:
        column_name = target_column
else:
    column_name = 'Target'

print(f"\nFirst 5 rows:")
print(df.head())
print(f"\nLast 5 rows:")
print(df.tail())

# Display target column info
print(f"\n=== Target Column Analysis ===")
print(f"Column name: '{column_name}'")
print(f"Data type: {df[column_name].dtype}")
print(f"Null values: {df[column_name].isnull().sum()}")

# Show sample values
print(f"\nSample target values (first 5):")
for i in range(min(5, len(df))):
    print(f"  Row {i}: {df[column_name].iloc[i]}")

# Check for increases
result = check_for_increases(df, column_name)

print(f"\n{'='*70}")
print(f"RESULTS: Checking if Target values ever INCREASE")
print(f"{'='*70}")
print(f"Total rows analyzed: {result['total_rows']}")
print(f"Number of comparisons: {result['total_rows'] - 1}")
print(f"\nStatistics:")
print(f"  • Decreases (target ↓): {result['decreases_count']}")
print(f"  • Equal (target =):     {result['equal_count']}")
print(f"  • Increases (target ↑): {result['increase_count']}")

if not result['has_increases']:
    print(f"\n{'✓'*35}")
    print(f"✓ RESULT: NO INCREASES FOUND!")
    print(f"✓ The Target values are NEVER increasing")
    print(f"✓ Values are either decreasing or staying the same")
    print(f"{'✓'*35}")
else:
    print(f"\n{'✗'*35}")
    print(f"✗ RESULT: INCREASES FOUND!")
    print(f"✗ The Target values DO INCREASE at {result['increase_count']} point(s)")
    print(f"{'✗'*35}")
    
    print(f"\n{'='*70}")
    print(f"DETAILS OF INCREASES (where Target value went UP)")
    print(f"{'='*70}")
    
    for idx, (i, curr_hex, curr_int, next_idx, next_hex, next_int) in enumerate(result['increases'][:20], 1):
        difference = next_int - curr_int
        print(f"\nIncrease #{idx}:")
        print(f"  Location: Row {i} → Row {next_idx}")
        print(f"  Row {i}:   {curr_hex}")
        print(f"  Row {next_idx}: {next_hex}")
        print(f"  As integers:")
        print(f"    Row {i}:   {curr_int}")
        print(f"    Row {next_idx}: {next_int}")
        print(f"  Increase amount: {difference} ({(difference/curr_int)*100:.2f}%)")
    
    if len(result['increases']) > 20:
        print(f"\n... and {len(result['increases']) - 20} more increases")

# Show trend visualization
print(f"\n{'='*70}")
print(f"TREND VISUALIZATION (first 30 values)")
print(f"{'='*70}")
print(f"{'Index':<8} {'Target (hex)':<45} {'Change'}")
print("-" * 70)

for i in range(min(30, result['total_rows'])):
    if i == 0:
        print(f"{i:<8} {result['values_original'][i][:42]:<42} (start)")
    else:
        if result['values_int'][i] < result['values_int'][i-1]:
            print(f"{i:<8} {result['values_original'][i][:42]:<42} ↓ DECREASE")
        elif result['values_int'][i] > result['values_int'][i-1]:
            print(f"{i:<8} {result['values_original'][i][:42]:<42} ↑ INCREASE ✗")
        else:
            print(f"{i:<8} {result['values_original'][i][:42]:<42} = EQUAL")

# Show last 30 values
print(f"\n{'='*70}")
print(f"TREND VISUALIZATION (last 30 values)")
print(f"{'='*70}")
print(f"{'Index':<8} {'Target (hex)':<45} {'Change'}")
print("-" * 70)

start_idx = max(0, result['total_rows'] - 30)
for i in range(start_idx, result['total_rows']):
    if i == start_idx:
        print(f"{i:<8} {result['values_original'][i][:42]:<42} (start of range)")
    else:
        if result['values_int'][i] < result['values_int'][i-1]:
            print(f"{i:<8} {result['values_original'][i][:42]:<42} ↓ DECREASE")
        elif result['values_int'][i] > result['values_int'][i-1]:
            print(f"{i:<8} {result['values_original'][i][:42]:<42} ↑ INCREASE ✗")
        else:
            print(f"{i:<8} {result['values_original'][i][:42]:<42} = EQUAL")

# Final summary
print(f"\n{'='*70}")
print(f"FINAL ANSWER")
print(f"{'='*70}")

if not result['has_increases']:
    print(f"\n✅ The Target values are ALWAYS decreasing or staying the same.")
    print(f"   NO INCREASES were found in the entire dataset.")
    print(f"\n   This means the mining difficulty either:")
    print(f"   • Increased (when target decreased), or")
    print(f"   • Stayed the same (when target was equal)")
else:
    print(f"\n❌ The Target values DO INCREASE at {result['increase_count']} point(s).")
    print(f"   This means the mining difficulty DECREASED at those points.")
    
print(f"\n{'='*70}")