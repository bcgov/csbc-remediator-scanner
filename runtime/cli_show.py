"""Printing a stored task: its exploration tree, assets and coverage."""


def parent_map(graph):
    """Each node's parent: the first spawns, yields or proves edge into it. Shared by `tree`
    and `runtime.ui`'s JSON graph, so the two never disagree on what the tree looks like."""
    parent = {}
    for edge in graph["edges"]:
        if edge["relation"] in ("spawns", "yields", "proves") and edge["target"] not in parent:
            parent[edge["target"]] = edge["source"]
    return parent


def tree(graph):
    """Text tree of the exploration graph. A node's parent is the first spawns, yields or proves edge."""
    nodes = {node["id"]: node for node in graph["nodes"]}
    parent = parent_map(graph)
    lines = []

    def walk(node_id, depth):
        node = nodes[node_id]
        lines.append(f"{'  ' * depth}{node['kind']}: {node['label']} [{node['state']}]")
        for child in graph["nodes"]:
            if parent.get(child["id"]) == node_id:
                walk(child["id"], depth + 1)

    for node in graph["nodes"]:
        if node["id"] not in parent:
            walk(node["id"], 0)
    return lines


def show(store, task_id):
    task, graph = store.task(task_id), store.graph(task_id)
    lines = [f"Task {task['id']}: {task['status']}, verdict {task['verdict']}",
             f"Goal: {task['goal']}",
             f"Planner: {task['planner']}; fixture: {task['fixture']}; "
             f"rounds {task['used_rounds']}/{task['max_rounds']}; steps {task['used_steps']}/{task['max_steps']}"]
    if task["error"]:
        lines.append(f"Error: {task['error']}")
    lines += ["", "Exploration graph:"] + ["  " + line for line in tree(graph["exploration"])]
    coverage = graph["coverage"]
    lines += ["", f"Assets ({coverage['covered']} of {coverage['total']} covered):"]
    lines += [f"  {row['kind']}: {row['label']} [{row['status']}]" for row in coverage["assets"]] or ["  (none)"]
    lines += ["", f"SQLite file: {store.root / 'runtime.sqlite3'}"]
    print("\n".join(lines))
