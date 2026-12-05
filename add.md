# Deploy DocSentry

DocSentry runs as one Python 3.12 web service. The instructor demo, public GitHub reads, ZIP uploads, and Markdown exports work with the default offline provider. The optional Groq provider adds model-written descriptions. Start in offline mode so that internet access and model quota are independent of your first demonstration.

## 1. Run on Windows

Extract the release and open a PowerShell terminal in the folder containing this file and the Dockerfile.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn docsentry.web.server:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. For macOS or Linux, use `python3.12 -m venv .venv`, `cp .env.example .env`, and `.venv/bin/python` for the remaining commands. Run the tests with the same interpreter and `-m pytest -q` from the project root.

## 2. Deploy with Render

1. Put the extracted project in a GitHub repository you control. Keep `render.yaml`, `Dockerfile`, `docsentry/`, and `sample_repo/` at the repository root. Commit the example environment file and keep your real `.env` local.
2. In Render, create a Blueprint, connect the repository, and review the service name, region, instance size, and price before applying it. The blueprint uses the Dockerfile, sets the offline provider, generates a workspace password and checks `/health`. Choose enough memory for two Python analysis processes plus the web service; start with at least 1 GiB for larger class demos.
3. Open the HTTPS service URL. In the service environment settings, retrieve the generated `WORKSPACE_PASSWORD`. Sign in with username **developer** and that password. You can replace it with your own randomly generated value through the host.
4. Check `/health` for `{"status":"ok"}`, run **Sample comparison**, expand a symbol, and download the Markdown. Repeat after enabling Groq. Give your instructor the service URL and workspace credential separately.

[Render Blueprint reference](https://render.com/docs/blueprint-spec)

### Docker alternative

```sh
docker build -t docsentry:local .
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 docsentry:local
```

Create `.env` from `.env.example` first. The container runs as a non-root user and honors the host's `PORT`. Use HTTPS at the hosting proxy for remote access.

## 3. Configuration

| Variable | Value to supply | Purpose |
| --- | --- | --- |
| `LLM_PROVIDER` | `mock` by default, or `groq` | Selects deterministic AST drafts or model generation. |
| `WORKSPACE_PASSWORD` | A long random secret for hosting | Protects the UI and run API with HTTP Basic authentication. Required for Groq. Blank enables local offline access without sign-in. |
| `GROQ_API_KEY` | Create a key in your Groq organization | Required only for Groq. Store it in the server environment. |
| `GROQ_MODEL` | Example: `llama-3.3-70b-versatile` | Choose a chat model available to your Groq account with JSON-object output. |
| `LLM_TIMEOUT` | Example file sets `15` seconds | Deadline per model request. |
| `LLM_MAX_RETRIES` | Example file sets `1` | Additional attempts on eligible provider failures. |
| `PORT` | Local Docker default `8000` | Container listen port. The local Uvicorn command uses its explicit port. |
| `DOCSENTRY_URL` | Optional CLI setting | Defaults to `http://127.0.0.1:8000`. Set to the deployed HTTPS origin for remote CLI use. |

For Groq, set the provider, API key, model ID, and password together, then restart or redeploy. The model receives the relevant symbol's source, signature, change facts and prior documentation, which may include proprietary code. Use offline mode for material you want to keep on the host. The interface identifies the active provider. A provider failure is visible on the affected row. Check model access, credentials and quota if this occurs. Public GitHub reading and the frontend require no GitHub or Higgsfield key.

[Groq keys](https://console.groq.com/keys) · [Groq model catalog](https://console.groq.com/docs/models)

## 4. Instructor walkthrough

1. **Show a change the audience can verify.** Choose Sample comparison and run it. Open `calculate_total`. The old signature accepts price and quantity. The new one adds `tax=0.0` and declares a float return. Expand the source docstring, draft, and six checks. Point out the difference between a structural check and proof of behavior.
2. **Switch to a real upstream project.** Choose GitHub repository, enter `pallets/click`, base `8.1.6`, target `8.1.7`. The tested comparison returned four changed class/method records in `src/click/shell_completion.py`. Clear the base to inventory a snapshot. Use the optional package/file field to focus a large report.
3. **Take a question live.** Paste a short Python function, load a UTF-8 `.py` file, or upload a ZIP. Review the signature and export the Markdown. The sample comparison works without external network access.

The console displays the equivalent client command. In a second terminal, with the server running:

```sh
python -m docsentry.web.cli --sample --output review.md
python -m docsentry.web.cli --github pallets/click --base 8.1.6 --head 8.1.7 --output click.md
python -m docsentry.web.cli --zip package.zip --output inventory.md
```

Use the virtual environment's Python. For a protected workspace, set `WORKSPACE_PASSWORD` in the CLI shell as well. `--checked-only` exits unsuccessfully when a draft needs review or a report is partial.

## 5. Optional GitHub draft pull request

The included **Prepare documentation review** workflow acts on the public repository containing the release. Install the workflow on its default branch, enable Actions, and allow Actions to create pull requests in repository settings. Run it from **Actions → Prepare documentation review → Run workflow** on a trusted branch. Supply two existing tags or commit SHAs and optionally a package path. It starts a local offline workbench, compares those revisions of that repository, and opens a draft PR containing `docs/docsentry-review.md` when the checked report changes. The workflow uses GitHub's job-scoped token. The dashboard itself needs read access only. The PR is a Markdown review report; applying individual docstrings is a maintainer decision.

[GitHub Actions repository settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository)

## 6. Operating limits and scaling

- GitHub input accepts a public `owner/repo` or an HTTPS GitHub repository URL. Supply branches, tags, or SHAs in the revision fields. For private source, upload a ZIP. GitHub archives must be reachable from the deployment network.
- Input limits per snapshot are 16 MiB compressed, 30,000 archive entries, 1,500 Python files, 12 MiB Python content and 512 KiB per Python file. A path filter narrows analysis after download. For archives above the intake limits, upload only the relevant package.
- The Python 3.12 parser handles top-level functions, async functions, classes, and their immediate methods. Newer syntax or unreadable inputs appear under skipped inputs. A class and one of its methods can both appear when the method changes. Static inspection cannot infer runtime types, dynamic dispatch or intent. Existing documentation can itself be stale.
- Each report displays up to 300 findings in deterministic order. Groq drafts the first 15 eligible report positions. Narrow the source selection for the rest. A failed structural check triggers one correction pass with its error messages. The final status records unresolved issues.
- The web process admits two runs concurrently. Each analysis runs in a separate short-lived Python process with a wall-clock deadline of 180 seconds including input fetch. Linux adds a worker CPU budget and address-space limit. Submitted repositories are parsed as text. Results live in the current browser page until exported.
- This deployment suits a shared instructor or team workspace. Enterprise rollout requires tenant identity and authorization, per-tenant quotas, audit retention, model-data governance and load testing against your repositories. For background jobs, move the existing worker behind a durable queue, return a job ID from the API and place reports in tenant-scoped storage. For private GitHub access, add a GitHub App with short-lived installation tokens.
- Deploy `docsentry.web.server:app`. The original `docsentry.app.main:app` is a separate local development API that accepts server filesystem paths.

## 7. Troubleshooting

| Symptom | What to check |
| --- | --- |
| Browser opens a sign-in dialog | Use `developer` and the service's current workspace password. |
| HTTP 413 | Reduce the archive or upload the Python package on its own. |
| HTTP 422 from GitHub | Verify repository visibility, owner/name, both revision identifiers, and path spelling. |
| Empty or partial report | Check skipped inputs, symbol scope, findings limit, and whether the revisions contain Python symbol changes. |
| HTTP 429 or 504 | Both run slots are busy or the run exceeded its deadline. Retry with a smaller package. |
| CI cannot open a PR | Check repository Actions permissions, organization policy, branch rules and the workflow run log. |
