
S_REF = 1_000_000  # bytes; same 1 MB reference block size used in parts a-c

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
ALL_NODES = sorted({n for a, b, *_ in LINKS for n in (a, b)})


def build_graph(removed_node=None):
    link_info = {}
    adjacency = {n: [] for n in ALL_NODES if n != removed_node}
    for a, b, bw, delay in LINKS:
        if removed_node in (a, b):
            continue
        link_info[(a, b)] = (bw, delay)
        link_info[(b, a)] = (bw, delay)
        adjacency[a].append(b)
        adjacency[b].append(a)
    return adjacency, link_info


def find_all_simple_paths(adjacency, start, end):
    paths = []
    stack = [(start, [start])]
    while stack:
        node, path_so_far = stack.pop()
        if node == end:
            paths.append(path_so_far)
            continue
        for neighbor in adjacency.get(node, []):
            if neighbor not in path_so_far:
                stack.append((neighbor, path_so_far + [neighbor]))
    return paths


def path_delay_ms(path, link_info, S_bytes):
    total = 0.0
    for u, v in zip(path, path[1:]):
        bw_mbps, delay_ms = link_info[(u, v)]
        total += delay_ms + (S_bytes * 8) / (bw_mbps * 1000)
    return total


def extreme_path(adjacency, link_info, u, v, S_bytes, pick):
    """pick='max' -> pessimistic/critical path (part a's definition).
    pick='min' -> best-case/optimal path (what real routing achieves)."""
    paths = find_all_simple_paths(adjacency, u, v)
    if not paths:
        return None, float("inf")
    scored = [(p, path_delay_ms(p, link_info, S_bytes)) for p in paths]
    return (max if pick == "max" else min)(scored, key=lambda t: t[1])


def diameter(nodes, adjacency, link_info, S_bytes, pick):
    worst = (None, None, -1.0)
    for i, u in enumerate(nodes):
        for v in nodes[i + 1:]:
            path, d = extreme_path(adjacency, link_info, u, v, S_bytes, pick)
            if d > worst[2]:
                worst = ((u, v), path, d)
    return worst


def main():
    base_adj, base_links = build_graph(removed_node=None)

    print("=" * 88)

    _, base_max = extreme_path(base_adj, base_links, "H", "G", S_REF, "max")
    print(f"Baseline H-G worst-case (critical) delay: {base_max:.2f} ms\n")
    for node in ALL_NODES:
        if node in ("H", "G"):
            continue
        adj, links = build_graph(removed_node=node)
        _, d = extreme_path(adj, links, "H", "G", S_REF, "max")
        print(f"  remove {node}: H-G worst-case delay = {d:8.2f} ms "
              f"(change: {d - base_max:+8.2f} ms)")

    print(f"\n{'=' * 88}")

    base_opt_path, base_opt = extreme_path(base_adj, base_links, "H", "G", S_REF, "min")
    print(f"Baseline H-G optimal path : {'-'.join(base_opt_path)}")
    print(f"Baseline H-G optimal delay: {base_opt:.2f} ms\n")

    print(f"{'node removed':>13s} {'new H-G best path':>28s} {'new delay ms':>14s} {'damage (ms)':>12s}")
    hg_results = []
    for node in ALL_NODES:
        if node in ("H", "G"):
            continue  # can't meaningfully remove the two endpoints we're measuring between
        adj, links = build_graph(removed_node=node)
        path, d = extreme_path(adj, links, "H", "G", S_REF, "min")
        damage = d - base_opt
        hg_results.append((node, path, d, damage))
        print(f"{node:>13s} {'-'.join(path):>28s} {d:>14.2f} {damage:>+12.2f}")

    hg_results.sort(key=lambda r: r[2], reverse=True)
    worst_node, worst_path, worst_delay, worst_damage = hg_results[0]

    print(f"\n{'=' * 88}")

    print(f"The dishonest node that damages H-G communication the most is: {worst_node}")
    print(f"  New H-G critical/best path : {'-'.join(worst_path)}")
    print(f"  New H-G Delta(S)           : {worst_delay:.2f} ms "
          f"(was {base_opt:.2f} ms, +{worst_damage:.2f} ms, "
          f"{100*worst_damage/base_opt:.1f}% worse)")

    print(f"{'=' * 88}")

    base_pair, base_dia_path, base_dia = diameter(ALL_NODES, base_adj, base_links, S_REF, "min")
    print(f"Baseline network diameter: {base_pair[0]}-{base_pair[1]} = {base_dia:.2f} ms "
          f"via {'-'.join(base_dia_path)}\n")

    net_results = []
    for node in ALL_NODES:
        adj, links = build_graph(removed_node=node)
        remaining = [n for n in ALL_NODES if n != node]
        pair, path, d = diameter(remaining, adj, links, S_REF, "min")
        net_results.append((node, pair, path, d, d - base_dia))
    net_results.sort(key=lambda r: r[3], reverse=True)
    net_worst = net_results[0]
    print(f"Network-wide worst defector: {net_worst[0]} -> new diameter pair "
          f"{net_worst[1][0]}-{net_worst[1][1]} = {net_worst[3]:.2f} ms "
          f"(+{net_worst[4]:.2f} ms vs baseline)")



if __name__ == "__main__":
    main()
