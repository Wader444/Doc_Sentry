from io import BytesIO
from zipfile import ZipFile
from fastapi.testclient import TestClient
from docsentry.web.server import app

client = TestClient(app, headers={"X-DocSentry": "workbench"})


def test_sample_compares_revisions():
    result = client.post("/api/run?mode=sample").json()
    row = next(r for r in result["rows"] if r["symbol"] == "calculate_total")
    assert "tax" in row["signature"] and "tax" not in row["previous"]
    assert row["status"] == "Checked" and len(row["checks"]) == 6


def test_python_parameter_kinds():
    code = "async def sample(a, /, *values, flag=True, **kwargs) -> str: pass"
    row = client.post("/api/run?mode=python", content=code).json()["rows"][0]
    assert row["signature"] == "async def sample(a, /, *values, flag = True, **kwargs) -> str"


def test_zip_and_partial_analysis():
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr("module/a.py", "def ok(): pass")
        z.writestr("module/b.py", "bad (")
    result = client.post("/api/run?mode=zip", content=buf.getvalue()).json()
    assert result["files"] == 1 and len(result["skipped"]) == 1
    assert result["rows"][0]["file"] == "module/a.py"


def test_rejects_invalid_input():
    assert client.post("/api/run?mode=github&repo=https://example.com").status_code == 422
    assert client.post("/api/run?mode=zip", content=b"bad").status_code == 422
    assert client.post("/api/run?mode=python", content=b"a" * 524289).status_code == 413
    assert client.post("/api/run?mode=python", content="").status_code == 422


def test_workspace_authentication(monkeypatch):
    from docsentry.web import server
    monkeypatch.setattr(server, "password", "test-workspace")
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 401
    assert client.get("/", auth=("developer", "test-workspace")).status_code == 200
    assert client.post("/api/run?mode=sample").status_code == 401


def test_critic_repairs_phantom_parameter(monkeypatch):
    import asyncio
    import time
    from docsentry.web import worker
    from docsentry.llm.mock_provider import MockProvider
    from docsentry.llm.schemas import GeneratedParameter

    class ScriptedProvider(MockProvider):
        name = "groq"

        async def generate(self, ctx):
            draft = await super().generate(ctx)
            if not ctx.validation_feedback:
                draft.parameters.append(GeneratedParameter(name="phantom", description="Invalid"))
            return draft

    monkeypatch.setattr(worker, "get_provider", ScriptedProvider)
    result = asyncio.run(worker.analyze("fixture", {}, {"m.py": "def f(x): pass"}, [], False, time.monotonic()))
    assert result["rows"][0]["status"] == "Checked"
