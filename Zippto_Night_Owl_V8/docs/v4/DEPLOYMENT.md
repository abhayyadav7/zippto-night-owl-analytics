# Deployment handbook

Use Python 3.12 and run commands from the extracted project. Keep the original dataset outside the repository. The only required UI service is Streamlit.

## Windows Command Prompt

```bat
cd Zippto_Night_Owl_V4
Setup.bat
Check-System.bat
.venv\Scripts\python.exe -m pip install -r models.txt -r requirements-api.txt
Test.bat
Start.bat
```

The third command after entering the folder adds optional ML and API packages for testing. Skip it for a lightweight dashboard. Setup and Start use the local .venv. To launch directly use `.venv\Scripts\python.exe -m streamlit run app.py`.

## Linux or macOS

```sh
cd Zippto_Night_Owl_V4
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -r models.txt -r requirements-api.txt
python -m pytest -q
python -m streamlit run app.py
```

Open http://localhost:8501. For the advanced provider stack run `python -m pip install -r requirements-advanced.txt` after installing the core. Individual advanced packages may require native libraries, network access, large downloads and a suitable host. The app does not read a .env file. Export variables in the parent shell or configure top-level Streamlit secrets. Never commit a real key. Offline text search uses no model. To populate the semantic model cache on an authorized machine, run `python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"` after installing the advanced packages. Indexing uses local files only. Set EMBED_MODEL if using a different compatible model path. Ollama needs ENABLE_OLLAMA=1, a local server on 127.0.0.1 port 11434 and the configured OLLAMA_MODEL. Set GEMINI_API_KEY only on trusted deployments. Review the exact sources and conversation before sending.

## Docker Compose

```sh
docker compose config --quiet
docker compose up --build dashboard
```

Open http://localhost:8501. Stop with `docker compose down`. To run standard models in Docker use `docker build --build-arg OPTIONAL=models -t zippto-models .` followed by `docker run --rm -p 127.0.0.1:8501:8501 zippto-models`. The advanced boosters and embedding stack are excluded from these images.

If the builder cannot reach PyPI, use a matching Linux Python 3.12 host to download wheels and supply them to BuildKit. Keep this directory outside the repository.

```sh
python -m pip download --only-binary=:all: -r requirements.txt -d ../zippto-wheels
docker build --build-context localwheels=../zippto-wheels --build-arg WHEELS=localwheels -t zippto-v4 .
docker run --rm -p 127.0.0.1:8501:8501 zippto-v4
```

## Optional private API

In API Handoff review the preview, download snapshot.json and install it under private/snapshot.json. The app does not send this file to the API. Protect it as confidential. Use an independent high-entropy bearer token of at least 32 characters. For a local test in a POSIX shell run

```sh
export ZIP_PTO_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(40))')"
export API_DOCS=1
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Alternatively set the token and run `docker compose --profile api up --build`. The API docs at http://localhost:8000/docs are opt-in for the local command and enabled in the loopback Compose profile. Leave API_DOCS unset on public hosts. GET /health is public. Supply an Authorization bearer header for GET /v1/metadata, /v1/pipeline, /v1/metrics, /v1/queries, /v1/forecasts and /v1/quality. POST /v1/simulation accepts the Scenario schema. POST /v1/report accepts a title and reviewed=true, and returns a PDF summary. Snapshot routes fail closed when no valid file is available.

For Render create a separate Python web service from the repository. Set the build command to `python -m pip install -r requirements.txt -r requirements-api.txt` and the start command to `python -m uvicorn api:app --host 0.0.0.0 --port $PORT`. Configure ZIP_PTO_API_TOKEN as a secret, upload an authorized snapshot using a private secret file and set SNAPSHOT_PATH to its absolute path. Use /health. Require TLS and restrict access at the platform boundary. Review current service limits and costs. The dashboard has no dependency on Render.

## GitHub and Streamlit Community Cloud

Create an empty repository and replace the account and repository in the remote URL. Inspect staged files for private data, keys, customer records, local models and snapshots before committing.

```sh
git init -b main
git add app.py api.py src tests .github/workflows/ci.yml .streamlit/config.toml .gitignore .dockerignore .env.example Dockerfile docker-compose.yml *.bat *.md requirements*.txt models.txt
git diff --cached --stat
git commit -m "Add Zippto Night Owl V4"
git remote add origin https://github.com/YOUR_ACCOUNT/YOUR_REPO.git
git push -u origin main
```

At share.streamlit.io create an app from the repository, main branch and app.py. Choose Python 3.12. The root requirements.txt installs only the core. To include standard ML, add a line containing `-r models.txt` to requirements.txt and recheck memory. Leave API and paid provider credentials unset. Set sharing to public only after confirming rights, and verify in a signed-out browser. The public UI has no login. Each visitor supplies their own authorized ZIP. Do not publish private assessment records or screenshots. GitHub Actions runs tests, builds the dashboard container and audits standard dependencies. Check build logs and resolve advisories before release.
