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
        trans_total += (S_bytes * 8) / (bw_mbps * 1000)
    return prop_total, trans_total, prop_total + trans_total


def critical_path_for(all_paths, S_bytes):
    return min(all_paths, key=lambda p: path_delay_ms(p, S_bytes)[2])


def main():
    all_paths = find_all_simple_paths("H", "G")

    print("=" * 78)
    # print("Step 1: does the critical H-G path change as S grows?")
    # print("=" * 78)
    sample_sizes = [100_000, 1_000_000]
    seen_routes = set()
    for S in sample_sizes:
        route = critical_path_for(all_paths, S)
        seen_routes.add(tuple(route))
        print(f"  S = {S:>12,} bytes  ->  critical route: {'-'.join(route)}")

    if len(seen_routes) == 1:
        print("\n=> The critical route is IDENTICAL for every S tested, so we can safely")
        print("   treat the critical path as fixed and write Delta(S) in closed form.")
    else:
        print("\n=> The critical route is NOT the same for tiny S as it is for realistic")
        print("   block sizes. Let's binary-search the exact crossover point so we know")
        print("   how much of a caveat this really is.")
        lo, hi = 1_000, 1_000_000
        route_lo = tuple(critical_path_for(all_paths, lo))
        for _ in range(40):
            mid = (lo + hi) / 2
            route_mid = tuple(critical_path_for(all_paths, mid))
            if route_mid == route_lo:
                lo = mid
            else:
                hi = mid
        print(f"   Crossover happens around S ~= {hi:,.0f} bytes ({hi/1000:.1f} KB):")
        print(f"     for S <  {hi:,.0f} B, critical route = {'-'.join(route_lo)}")
        print(f"     for S >= {hi:,.0f} B, critical route = "
              f"{'-'.join(critical_path_for(all_paths, hi))}")
        print(f"   Both of the block sizes given in the assignment (100 KB and 1 MB) sit")
        print(f"   safely above this crossover, and no realistic block size is smaller")
        print(f"   than a few KB, so for the *practically relevant* range of S the critical")
        print(f"   path is effectively fixed. We use that large-S route for the rest of")
        print(f"   this analysis.")

    critical_route = list(critical_path_for(all_paths, 500_000))
    print(f"\nUsing critical path (valid for realistic block sizes, S >= ~100KB): "
          f"{'-'.join(critical_route)}")

    A = 0.0   # ms, constant propagation term
    inv_bw_sum = 0.0  # sum(1/Mbps)
    print("\nLinks on the critical path:")
    for u, v in zip(critical_route, critical_route[1:]):
        bw, delay = link_info[(u, v)]
        A += delay
        inv_bw_sum += 1 / bw
        # print(f"  {u}-{v}: bandwidth={bw} Mbps, propagation={delay} ms")
    C = (8 / 1000) * inv_bw_sum  # ms per byte

    print(f"\nDelta(S) = A + C*S")
    print(f"  A (sum of propagation delays)      = {A:.4f} ms")
    print(f"  C (transmission-delay coefficient) = {C:.8f} ms/byte")
    print(f"  => Delta(S) = {A:.2f} + {C:.8f} * S   [S in bytes, Delta in ms]")

    print(f"\nStability constraint:  T >= 5 * Delta(S)")
    print(f"  => T_min(S) = {5*A:.2f} + {5*C:.8f} * S   [ms]")

    max_throughput = 1 / (5 * C)  # bytes/ms, as S -> infinity
    # print(f"\nThroughput(S) = S / T_min(S)  ->  as S -> infinity, "
    #       f"Throughput -> 1/(5C) = {max_throughput:.4f} bytes/ms ")

    print(f"\n{'S (bytes)':>14s} {'Delta(S) ms':>14s} {'T_min ms':>12s} "
          f"{'throughput B/ms':>16s}")
    for S in [100_000, 1_000_000]:
        delta = A + C * S
        t_min = 5 * delta
        thr = S / t_min
        print(f"{S:>14,} {delta:>14.2f} {t_min:>12.2f} {thr:>16.4f} "
              f"{100*thr/max_throughput:>12.2f}%")

    def S_for_fraction(f):
        return f * A / (C * (1 - f))

    # print("\nRecommended operating points (fraction of theoretical max throughput):")
    for f in (0.5, 0.8, 0.9, 0.95, 0.99):
        S_target = S_for_fraction(f)
        delta = A + C * S_target
        T_target = 5 * delta
        # print(f"  f={f:>4.0%}:  S* = {S_target:>14,.0f} bytes "
        #       f"({S_target/1e6:6.2f} MB),  T* = {T_target:>10,.1f} ms "
        #       f"({T_target/1000:6.2f} s)")


if __name__ == "__main__":
    main()
