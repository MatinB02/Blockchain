LINKS = [
    ("A", "B", 100, 85),
    ("A", "C", 100, 85),
    ("B", "D", 30, 110),
    ("B", "E", 50, 95),
    ("C", "F", 10, 15),
    ("C", "G", 40, 105),
    ("D", "E", 100, 8),
    ("D", "H", 50, 20),
    ("E", "F", 20, 120),
    ("E", "H", 15, 115),
    ("F", "G", 100, 8),
]

link_info = {}
adjacency = {}
for a, b, bw, delay in LINKS:
    link_info[(a, b)] = (bw, delay)
    link_info[(b, a)] = (bw, delay)
    adjacency.setdefault(a, []).append(b)
    adjacency.setdefault(b, []).append(a)


def find_all_simple_paths(start, end):
    paths = []
    stack = [(start, [start])]
    while stack:
        node, path_so_far = stack.pop()
        if node == end:
            paths.append(path_so_far)
            continue
        for neighbor in adjacency[node]:
            if neighbor not in path_so_far:
                stack.append((neighbor, path_so_far + [neighbor]))
    return paths


def path_delay_ms(path, S_bytes):
    prop_total = 0.0
    trans_total = 0.0
    for u, v in zip(path, path[1:]):
        bw_mbps, delay_ms = link_info[(u, v)]
        prop_total += delay_ms
        # S bits / (bw_mbps * 1e6 bits/s) * 1000 ms/s  ==  S*8 / (bw_mbps*1000)
        trans_total += (S_bytes * 8) / (bw_mbps * 1000)
    return prop_total, trans_total, prop_total + trans_total


def report_for_scenario(all_paths, S_bytes, label):
    print(f"\n{'=' * 78}")
    print(f"Scenario: {label}  (S = {S_bytes:,} bytes)")
    print(f"{'=' * 78}")
    rows = []
    for path in all_paths:
        prop, trans, total = path_delay_ms(path, S_bytes)
        rows.append((path, prop, trans, total))
    rows.sort(key=lambda r: r[3])

    print(f"{'route (H -> G)':45s} {'prop(ms)':>10s} {'trans(ms)':>10s} {'total(ms)':>10s}")
    for path, prop, trans, total in rows:
        route_str = "-".join(path)
        print(f"{route_str:45s} {prop:10.2f} {trans:10.2f} {total:10.2f}")

    best = rows[0]      # optimal path  -> minimum total delay
    worst = rows[-1]    # critical path -> maximum total delay
    print("-" * 78)
    print(f"OPTIMAL  path (min delay): {'-'.join(best[0])}   -> {best[3]:.2f} ms "
          f"(prop {best[1]:.2f} ms + trans {best[2]:.2f} ms)")
    print(f"CRITICAL path (max delay): {'-'.join(worst[0])}   -> {worst[3]:.2f} ms "
          f"(prop {worst[1]:.2f} ms + trans {worst[2]:.2f} ms)")
    return best, worst


def main():
    all_paths = find_all_simple_paths("H", "G")
    print(f"Found {len(all_paths)} distinct simple paths between H and G.")

    best_100kb, worst_100kb = report_for_scenario(all_paths, 100 * 1000, "S = 100 KB")
    best_1mb, worst_1mb = report_for_scenario(all_paths, 1 * 1000 * 1000, "S = 1 MB")

    print(f"\n{'=' * 78}")

    same_critical = worst_100kb[0] == worst_1mb[0]
    same_optimal = best_100kb[0] == best_1mb[0]

    print(f"Critical path unchanged between the two block sizes? {same_critical}")
    print(f"  100KB critical route: {'-'.join(worst_100kb[0])}  ({worst_100kb[3]:.2f} ms)")
    print(f"  1MB   critical route: {'-'.join(worst_1mb[0])}  ({worst_1mb[3]:.2f} ms)")
    print(f"Optimal path unchanged between the two block sizes?  {same_optimal}")
    print(f"  100KB optimal route:  {'-'.join(best_100kb[0])}  ({best_100kb[3]:.2f} ms)")
    print(f"  1MB   optimal route:  {'-'.join(best_1mb[0])}  ({best_1mb[3]:.2f} ms)")

    growth_critical = worst_1mb[3] / worst_100kb[3]
    growth_optimal = best_1mb[3] / best_100kb[3]
    print(f"\nCritical-path delay grew by a factor of {growth_critical:.2f}x "
          f"when S went from 100KB to 1MB.")
    print(f"Optimal-path delay grew by a factor of {growth_optimal:.2f}x "
          f"over the same change.")



if __name__ == "__main__":
    main()
