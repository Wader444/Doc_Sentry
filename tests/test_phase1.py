import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from docsentry.app.main import app
from docsentry.change_engine.detector import analyze_repository


@pytest.fixture
def temp_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".git").mkdir()
    return repo


def write_file(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_whitespace_only_change_ignored(temp_repo):
    src = "def add(a, b):\n    return a + b\n"
    write_file(temp_repo / "calc.py", src)

    before = {"calc.py": src}
    after = {"calc.py": "def add(a, b):\n    return  a + b   \n"}

    result = analyze_repository(before, after)
    assert result[0].documentation_impact.value == "NONE"


def test_parameter_and_return_changes_detected(temp_repo):
    before = {
        "calc.py": "def multiply(a, b):\n    return a * b\n"
    }
    after = {
        "calc.py": "def multiply(a, b, c=1) -> float:\n    return a * b * c\n"
    }

    result = analyze_repository(before, after)
    assert len(result) >= 1
    change_types = {item.change_type for item in result}
    assert "modified" in change_types
    assert any(item.documentation_impact.value == "HIGH" for item in result)


def test_class_method_and_docstring_changes_detected(temp_repo):
    before = {
        "handlers.py": "class Greeter:\n    def greet(self, name):\n        \"\"\"Return a greeting.\"\"\"\n        return f'Hello {name}'\n"
    }
    after = {
        "handlers.py": "class Greeter:\n    def greet(self, name, suffix='!'):\n        \"\"\"Return a greeting with punctuation.\"\"\"\n        return f'Hello {name}{suffix}'\n"
    }

    result = analyze_repository(before, after)
    assert any(item.symbol_name == "Greeter.greet" for item in result)
    assert any(item.documentation_impact.value in {"HIGH", "MEDIUM"} for item in result)


def test_api_analyze_endpoint(temp_repo):
    write_file(temp_repo / "api_example.py", "def do_work(x):\n    return x * 2\n")

    client = TestClient(app)
    response = client.post("/analyze", json={"repo_path": str(temp_repo)})
    assert response.status_code == 200
    payload = response.json()
    assert "results" in payload
    assert isinstance(payload["results"], list)
