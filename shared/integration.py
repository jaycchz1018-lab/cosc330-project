import json
import os
from pathlib import Path
from uuid import uuid4

from lupa import LuaRuntime, lua_type
from neo4j import GraphDatabase


def load_lua_config(path):
    lua = LuaRuntime(unpack_returned_tuples=True)
    config = lua.execute(Path(path).read_text(encoding="utf-8"))
    if not hasattr(config, "items"):
        raise ValueError(f"{path} must return a Lua table")

    values = dict(config.items())
    if any(not isinstance(key, str) for key in values):
        raise ValueError(f"{path} configuration keys must be strings")
    if any(lua_type(value) == "table" for value in values.values()):
        raise ValueError(f"{path} values must be scalar")
    return values


class EventRecorder:
    def __init__(self):
        uri = os.environ.get("NEO4J_URI")
        username = os.environ.get("NEO4J_USERNAME")
        password = os.environ.get("NEO4J_PASSWORD")
        if not uri or not username or not password:
            raise RuntimeError(
                "Set NEO4J_URI, NEO4J_USERNAME, and NEO4J_PASSWORD before starting"
            )

        self.database = os.environ.get("NEO4J_DATABASE", "neo4j")
        self.driver = GraphDatabase.driver(uri, auth=(username, password))
        self.driver.verify_connectivity()

    def record(self, event_type, **details):
        query = """
        CREATE (:OperationEvent {
            event_id: $event_id,
            event_type: $event_type,
            occurred_at: datetime(),
            details_json: $details_json
        })
        """
        with self.driver.session(database=self.database) as session:
            session.run(
                query,
                event_id=str(uuid4()),
                event_type=event_type,
                details_json=json.dumps(details, sort_keys=True),
            ).consume()

    def close(self):
        self.driver.close()

    def __enter__(self):
        return self

    def __exit__(self, exception_type, exception, traceback):
        self.close()
