import asyncio
import socket
import sys
from datetime import timedelta
from pathlib import Path

import httpx
from conftest import MAIN

from app import checks, notifier, scheduler, tenancy
from app.main import app
from app.models import Probe, aware, utcnow

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repository root, for the probe package
from probe.__main__ import Probe as ProbeProgram  # noqa: E402


def make_probe(client, su, name):
    r = client.post("/api/probes", json={"name": name}, headers=su)
    assert r.status_code == 201, r.text
    return r.json()


def make_monitor(client, su, **body):
    r = client.post("/api/monitors", json=body, headers=su)
    assert r.status_code == 201, r.text
    return r.json()


def sync(client, token, results=()):
    return client.post("/api/probe/sync", json={"version": "test", "results": list(results)},
                       headers={"Authorization": f"Bearer {token}"})


def test_probe_sync_and_results(client, su):
    p = make_probe(client, su, "home-a")
    assert p["token"].startswith(f"{MAIN}.") and not p["online"]
    assert client.post("/api/probes", json={"name": "home-a"}, headers=su).status_code == 409
    mine = make_monitor(client, su, name="nas", type="tcp", target="192.168.1.10", port=445, probe_id=p["id"])
    other = make_monitor(client, su, name="other", type="tcp", target="203.0.113.1", port=22)

    assert sync(client, "default.wrong").status_code == 401
    r = sync(client, p["token"], [
        {"monitor_id": mine["id"], "status": "up", "latency_ms": 3.5, "message": "Port 445 open"},
        {"monitor_id": other["id"], "status": "down", "message": "not mine"},
    ])
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["name"] == "home-a" and [j["id"] for j in data["monitors"]] == [mine["id"]]
    assert client.get(f"/api/monitors/{mine['id']}", headers=su).json()["status"] == "up"
    assert client.get(f"/api/monitors/{other['id']}", headers=su).json()["status"] == "pending"

    listed = {x["name"]: x for x in client.get("/api/probes", headers=su).json()}
    assert listed["home-a"]["online"] and listed["home-a"]["monitors"] == 1 and listed["home-a"]["version"] == "test"
    assert listed["home-a"]["last_ip"] == "testclient"
    first_since = listed["home-a"]["online_since"]
    assert first_since

    # Check now is handed to the probe on its next sync
    assert client.post(f"/api/monitors/{mine['id']}/check", headers=su).status_code == 202
    assert sync(client, p["token"]).json()["run_now"] == [mine["id"]]
    assert sync(client, p["token"]).json()["run_now"] == []
    again = {x["name"]: x for x in client.get("/api/probes", headers=su).json()}
    assert again["home-a"]["online_since"] == first_since

    # A new token replaces the old one
    fresh = client.post(f"/api/probes/{p['id']}/token", headers=su).json()["token"]
    assert sync(client, p["token"]).status_code == 401
    assert sync(client, fresh).status_code == 200


def test_probe_validation(client, su):
    body = {"name": "x", "type": "push", "probe_id": 1}
    assert client.post("/api/monitors", json=body, headers=su).status_code == 422
    body = {"name": "x", "type": "tcp", "target": "h", "port": 1, "probe_id": 9999}
    assert client.post("/api/monitors", json=body, headers=su).status_code == 422
    body = {"name": "x", "type": "docker", "target": "bad name!"}
    assert client.post("/api/monitors", json=body, headers=su).status_code == 422
    body = {"name": "x", "type": "docker", "target": "pihole"}
    assert client.post("/api/monitors", json=body, headers=su).status_code == 201


def test_probe_offline_alert_once(client, su, monkeypatch):
    sent = []

    async def fake_send(channels, alert, emails=None, smtp=None, log=None):
        sent.append(alert)
        return []

    monkeypatch.setattr(notifier, "send", fake_send)
    p = make_probe(client, su, "home-b")
    m = make_monitor(client, su, name="router", type="ping", target="192.168.1.1", probe_id=p["id"])
    sync(client, p["token"], [{"monitor_id": m["id"], "status": "up", "latency_ms": 1}])

    with tenancy.session_for(MAIN) as db:
        row = db.get(Probe, p["id"])
        row.last_seen_at, row.online_since = utcnow() - timedelta(minutes=5), utcnow() - timedelta(hours=1)
        db.commit()
    asyncio.run(scheduler.check_probes(MAIN))
    asyncio.run(scheduler.check_probes(MAIN))
    assert [(a.monitor, a.status) for a in sent] == [("Private location home-b", "down")]
    got = client.get(f"/api/monitors/{m['id']}", headers=su).json()
    assert got["status"] == "pending" and "offline" in got["last_message"]

    sync(client, p["token"], [{"monitor_id": m["id"], "status": "up", "latency_ms": 1}])
    assert [(a.monitor, a.status) for a in sent][-1] == ("Private location home-b", "up")
    with tenancy.session_for(MAIN) as db:
        # Back online after the gap: the online timer restarts
        assert utcnow() - aware(db.get(Probe, p["id"]).online_since) < timedelta(minutes=1)
    assert client.get(f"/api/monitors/{m['id']}", headers=su).json()["status"] == "up"


def test_rename_probe(client, su):
    a = make_probe(client, su, "home-d")
    make_probe(client, su, "home-e")
    m = make_monitor(client, su, name="tv", type="ping", target="192.168.1.30", probe_id=a["id"])
    r = client.put(f"/api/probes/{a['id']}", json={"name": "Chennai-Office"}, headers=su)
    assert r.status_code == 200 and r.json()["name"] == "Chennai-Office" and r.json()["monitors"] == 1
    assert client.get(f"/api/monitors/{m['id']}", headers=su).json()["probe_id"] == a["id"]
    assert sync(client, a["token"]).json()["name"] == "Chennai-Office"
    assert client.put(f"/api/probes/{a['id']}", json={"name": "home-e"}, headers=su).status_code == 409
    assert client.put("/api/probes/9999", json={"name": "x"}, headers=su).status_code == 404
    assert client.put(f"/api/probes/{a['id']}", json={"name": "y"}).status_code in (401, 403)


def test_probe_update_available_when_newer_image_released(client, su):
    p = make_probe(client, su, "home-f")

    def report(build):
        body = {"version": "test", "results": []}
        if build is not None:
            body["build"] = build
        assert client.post("/api/probe/sync", json=body, headers={"Authorization": f"Bearer {p['token']}"}).status_code == 200
        return {x["name"]: x for x in client.get("/api/probes", headers=su).json()}["home-f"]

    try:
        scheduler.LATEST_PROBE["build"] = None
        assert report("aaaa")["update_available"] is False  # registry unknown
        assert report(None)["update_available"] is False
        scheduler.LATEST_PROBE["build"] = "bbbb"
        got = report("aaaa")
        assert got["update_available"] is True and got["build"] == "aaaa"
        assert report("bbbb")["update_available"] is False
        assert report("")["update_available"] is False  # started from source
        assert report(None)["update_available"] is True  # image older than the build id
        body = {"version": "test", "build": "not hex!", "results": []}
        assert client.post("/api/probe/sync", json=body, headers={"Authorization": f"Bearer {p['token']}"}).status_code == 422
    finally:
        scheduler.LATEST_PROBE["build"] = None


def test_image_revision_reads_label_of_linux_manifest(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/manifests/latest"):
            return httpx.Response(200, json={"manifests": [
                {"digest": "sha256:att", "platform": {"os": "unknown", "architecture": "unknown"}},
                {"digest": "sha256:amd", "platform": {"os": "linux", "architecture": "amd64"}}]})
        if path.endswith("/manifests/sha256:amd"):
            return httpx.Response(200, json={"config": {"digest": "sha256:cfg"}})
        if path.endswith("/blobs/sha256:cfg"):
            return httpx.Response(200, json={"config": {"Labels": {"org.opencontainers.image.revision": "abc123"}}})
        return httpx.Response(404)

    monkeypatch.setattr(checks, "http_client", lambda policy, **kw: httpx.AsyncClient(
        transport=httpx.MockTransport(handler), follow_redirects=True))
    assert asyncio.run(checks.image_revision("registry.example.com/org/probe:latest")) == "abc123"


def test_delete_probe_moves_monitors_back(client, su):
    p = make_probe(client, su, "home-c")
    m = make_monitor(client, su, name="cam", type="ping", target="192.168.1.20", probe_id=p["id"])
    assert client.delete(f"/api/probes/{p['id']}", headers=su).status_code == 204
    assert client.get(f"/api/monitors/{m['id']}", headers=su).json()["probe_id"] is None


def test_docker_check_without_socket(monkeypatch):
    monkeypatch.setattr(checks, "DOCKER_SOCKET", "/nope/docker.sock")
    m = type("M", (), {"type": "docker", "target": "web", "timeout_sec": 2, "retries": 0,
                       "latency_threshold_ms": None})()
    result = asyncio.run(checks.run_check(m))
    assert result.status == "down" and "not found" in result.message


def test_probe_program_end_to_end(client, su):
    """The real probe loop against the API: it gets its job, runs a TCP check and reports UP."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen()
    port = server.getsockname()[1]
    p = make_probe(client, su, "home-d")
    m = make_monitor(client, su, name="local", type="tcp", target="127.0.0.1", port=port, probe_id=p["id"])

    async def run():
        program = ProbeProgram("http://test", p["token"])
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     headers={"Authorization": f"Bearer {p['token']}"}) as http:
            await program.sync(http)
            assert list(program.jobs) == [m["id"]]
            program.start_due_checks()
            await asyncio.gather(*program.tasks)
            assert len(program.results) == 1
            await program.sync(http)
            assert program.results == []

    try:
        asyncio.run(run())
    finally:
        server.close()
    got = client.get(f"/api/monitors/{m['id']}", headers=su).json()
    assert got["status"] == "up" and got["last_message"] == f"Port {port} open"
