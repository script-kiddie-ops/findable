"""Slice 9: composition root, writer queue, health, container files."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest
import yaml

from findable.config import ConfigError, SecretEnvError, reject_secrets_in_environ
from findable.health import EXPECTED_ONTOLOGY_REVISION, check_database
from findable.main import bootstrap_runtime, try_bootstrap_before_database
from findable.store import apply_schema, open_writer
from findable.telegram import OutboundTransport, StandInTransport, TransportOpenResult
from findable.writer import SqliteWriter

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_ROOT = REPO_ROOT / "app"
SCHEMA = APP_ROOT / "schema.sql"


def _minimal_config(database_path: str, **overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "routing_ai_model": "test-model",
        "base_url": "https://router.example/v1",
        "database_path": database_path,
        "allowed_chat_ids": [1001],
        "household_timezone": "Europe/Moscow",
        "interface_language": "ru",
    }
    base.update(overrides)
    return base


def _write_yaml(path: Path, payload: dict[str, object]) -> None:
    path.write_text(yaml.safe_dump(payload), encoding="utf-8")


def test_missing_required_field_exits_before_database(tmp_path: Path) -> None:
    cfg = tmp_path / "config.yaml"
    db_path = tmp_path / "never-created.sqlite"
    payload = _minimal_config(str(db_path))
    del payload["household_timezone"]
    _write_yaml(cfg, payload)
    with pytest.raises(ConfigError):
        try_bootstrap_before_database(cfg)
    assert not db_path.exists()


def test_secret_only_in_environment_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = tmp_path / "config.yaml"
    db_path = tmp_path / "unused.sqlite"
    _write_yaml(cfg, _minimal_config(str(db_path)))
    monkeypatch.setenv("BOT_TOKEN", "not-a-real-token")
    with pytest.raises(SecretEnvError):
        reject_secrets_in_environ()


def test_missing_token_file_does_not_call_transport(tmp_path: Path) -> None:
    cfg = tmp_path / "config.yaml"
    db_path = tmp_path / "data.sqlite"
    secrets = tmp_path / "secrets"
    secrets.mkdir()
    _write_yaml(cfg, _minimal_config(str(db_path)))

    calls: list[str] = []

    def tracking_factory(_token_path: Path) -> OutboundTransport | TransportOpenResult:
        calls.append("open")
        return StandInTransport()

    runtime = bootstrap_runtime(
        cfg,
        secrets_dir=secrets,
        transport_factory=tracking_factory,
        skip_secret_env_check=True,
    )
    assert calls == []
    assert runtime.transport is None
    transport = StandInTransport()
    runtime.transport = transport
    runtime.writer.close()
    assert transport.sent == []


def test_health_ontology_revision(tmp_path: Path) -> None:
    good_path = tmp_path / "health-good.sqlite"
    conn = open_writer(good_path)
    apply_schema(conn, SCHEMA)
    conn.close()
    assert check_database(good_path) is True

    bad_path = tmp_path / "health-bad.sqlite"
    bad = open_writer(bad_path)
    bad.executescript(
        """
        PRAGMA foreign_keys = ON;
        CREATE TABLE schema_meta (ontology_revision TEXT NOT NULL);
        INSERT INTO schema_meta (ontology_revision) VALUES ('wrong-revision');
        """
    )
    bad.close()
    assert check_database(bad_path) is False


def test_writer_serializes_two_writes(tmp_path: Path) -> None:
    db_path = tmp_path / "writer.sqlite"
    writer = SqliteWriter(db_path)
    active = 0
    peak = 0
    lock = threading.Lock()

    def write(_conn: object) -> None:
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.05)
        with lock:
            active -= 1

    def run() -> None:
        writer.call(write)

    threads = [threading.Thread(target=run), threading.Thread(target=run)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    writer.close()
    assert peak == 1


def test_docker_files_present() -> None:
    dockerfile = APP_ROOT / "Dockerfile"
    compose = APP_ROOT / "docker-compose.yml"
    assert dockerfile.is_file()
    assert compose.is_file()
    data = yaml.safe_load(compose.read_text(encoding="utf-8"))
    services = data["services"]
    assert "app" in services
    app = services["app"]
    assert "ports" not in app
    litestream_names = [name for name, svc in services.items() if "litestream" in name.lower()]
    assert len(litestream_names) == 1
    litestream = services[litestream_names[0]]
    assert litestream.get("profiles") == ["s3"]


def test_load_settings_matches_expected_revision() -> None:
    assert EXPECTED_ONTOLOGY_REVISION == "2026-11-23"
