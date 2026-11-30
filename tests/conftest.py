import pytest

from tools.common import store


@pytest.fixture(autouse=True)
def isolated_store(tmp_path, monkeypatch):
    """Cada prueba usa su propio store/outbox local y nunca toca AWS."""
    for var in ("TICKETS_TABLE", "NOTIFY_TOPIC_ARN", "STATE_MACHINE_ARN"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("OPSCLOUD_LOCAL_OUTBOX", str(tmp_path / "outbox.jsonl"))
    store.reset_store(store.LocalStore(str(tmp_path / "store.json")))
    yield tmp_path
    store.reset_store(None)
