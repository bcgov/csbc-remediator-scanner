"""SQL text for the runtime store: schema, migration and graph queries."""

from .contracts import APPROVAL_STATUSES, NODE_KINDS, RELATIONS, SCHEMA_VERSION


def _quoted(values):
    return ",".join("'" + value + "'" for value in values)


def _nodes_sql(name):
    return f"""
CREATE TABLE {name}(
 id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id),
 kind TEXT NOT NULL CHECK(kind IN ({_quoted(NODE_KINDS)})),
 label TEXT NOT NULL, state TEXT NOT NULL, tool TEXT, claim TEXT,
 priority INTEGER NOT NULL DEFAULT 0, payload TEXT NOT NULL DEFAULT '{{}}',
 last_heartbeat_at REAL,
 UNIQUE(task_id,id)
)"""


def _edges_sql(name):
    return f"""
CREATE TABLE {name}(
 task_id TEXT NOT NULL, source TEXT NOT NULL, target TEXT NOT NULL,
 relation TEXT NOT NULL CHECK(relation IN ({_quoted(RELATIONS)})),
 PRIMARY KEY(source,target,relation),
 FOREIGN KEY(task_id,source) REFERENCES nodes(task_id,id),
 FOREIGN KEY(task_id,target) REFERENCES nodes(task_id,id)
)"""


def _asset_edges_sql(name):
    return f"""
CREATE TABLE {name}(
 app TEXT NOT NULL, source TEXT NOT NULL, target TEXT NOT NULL,
 relation TEXT NOT NULL CHECK(length(relation) BETWEEN 1 AND 40),
 PRIMARY KEY(source,target,relation),
 FOREIGN KEY(source,app) REFERENCES assets(id,app),
 FOREIGN KEY(target,app) REFERENCES assets(id,app)
)"""


APPROVALS_SQL = f"""
CREATE TABLE IF NOT EXISTS approvals(
 id TEXT PRIMARY KEY, task_id TEXT NOT NULL, intent_id TEXT NOT NULL, tool TEXT NOT NULL,
 scope TEXT NOT NULL, scope_sha256 TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ({_quoted(APPROVAL_STATUSES)})),
 decided_by TEXT, decided_at REAL, created_at REAL NOT NULL,
 UNIQUE(task_id,intent_id),
 FOREIGN KEY(task_id,intent_id) REFERENCES nodes(task_id,id)
);
"""

# No foreign key and not in MaintenanceMixin._RESET_ORDER: the DEV reset must never refill a grant's run budget.
CUSTOM_RUNS_SQL = ("CREATE TABLE IF NOT EXISTS custom_path_runs(grant_id TEXT NOT NULL, task_id TEXT NOT NULL, "
                   "steps INTEGER NOT NULL, PRIMARY KEY(grant_id,task_id))")

SCHEMA = """
CREATE TABLE tasks(
 id TEXT PRIMARY KEY, app TEXT NOT NULL, goal TEXT NOT NULL,
 stage TEXT NOT NULL CHECK(stage='00_discover'), fixture TEXT NOT NULL,
 planner TEXT NOT NULL, status TEXT NOT NULL,
 created_at REAL NOT NULL, updated_at REAL NOT NULL, started_at REAL, deadline REAL,
 max_seconds INTEGER NOT NULL, max_rounds INTEGER NOT NULL, max_steps INTEGER NOT NULL,
 used_rounds INTEGER NOT NULL DEFAULT 0, used_steps INTEGER NOT NULL DEFAULT 0,
 run_id TEXT NOT NULL, target TEXT, error TEXT, verdict TEXT NOT NULL DEFAULT 'not_evaluated',
 UNIQUE(id,app)
);
CREATE TABLE assets(
 id TEXT PRIMARY KEY, app TEXT NOT NULL, asset_key TEXT NOT NULL,
 kind TEXT NOT NULL, label TEXT NOT NULL, synthetic INTEGER NOT NULL DEFAULT 1,
 review_status TEXT NOT NULL DEFAULT 'unreviewed', UNIQUE(app,asset_key), UNIQUE(id,app)
);
""" + _asset_edges_sql("asset_edges") + ";" + _nodes_sql("nodes") + ";" + _edges_sql("edges") + f""";
CREATE TABLE anchors(
 task_id TEXT NOT NULL, node_id TEXT NOT NULL, asset_id TEXT NOT NULL, app TEXT NOT NULL,
 PRIMARY KEY(node_id,asset_id),
 FOREIGN KEY(task_id,node_id) REFERENCES nodes(task_id,id),
 FOREIGN KEY(task_id,app) REFERENCES tasks(id,app),
 FOREIGN KEY(asset_id,app) REFERENCES assets(id,app)
);
CREATE TABLE evidence(
 id TEXT PRIMARY KEY, task_id TEXT NOT NULL, intent_id TEXT NOT NULL,
 sha256 TEXT NOT NULL, bytes INTEGER NOT NULL, body TEXT NOT NULL,
 UNIQUE(task_id,intent_id),
 FOREIGN KEY(task_id,intent_id) REFERENCES nodes(task_id,id)
);
CREATE TABLE events(
 sequence INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL REFERENCES tasks(id),
 kind TEXT NOT NULL, message TEXT NOT NULL, created_at REAL NOT NULL
);
""" + APPROVALS_SQL + CUSTOM_RUNS_SQL + f";PRAGMA user_version={SCHEMA_VERSION};"
