# V8 deployment

## Local Linux or macOS

~~~bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-api.txt -r models.txt
python run.py
python -m pytest -q
python -m streamlit run app.py
~~~

## Private FastAPI on Windows

Run Setup.bat and the rebuild in README.md first. Keep the generated token in the current shell. Use a second session for the dashboard.

~~~powershell
$env:ZIP_PTO_API_TOKEN = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
~~~

The public health route is /health. Send the bearer token to /v1/metrics, /v1/queries, /v1/forecasts and /v1/quality. These serve private/snapshot.json written by run.py. Never put the token in the URL.

## Docker

~~~bash
docker compose config --quiet
docker compose up --build dashboard
~~~

The dashboard binds to localhost port 8501. For the API set ZIP_PTO_API_TOKEN and generate the snapshot first, then run docker compose --profile api up --build. For an offline Linux x86-64 build, download matching Python 3.12 wheels on a trusted Linux machine.

~~~bash
python -m pip download --only-binary=:all: -r requirements.txt -d ../wheels
docker build --build-context wheelslocal=../wheels --build-arg WHEELS=wheelslocal -t zippto-v8 .
docker run --rm -p 127.0.0.1:8501:8501 zippto-v8
~~~

An offline container can use an original archive mounted read-only at /data/v11.zip with ZIP_PTO_DATA=/data/v11.zip. Do not copy it into the image.

## GitHub and Streamlit Community Cloud

From a freshly extracted, reviewed release, sign into GitHub CLI. Confirm rights to share analysis outputs and to fetch the source from a hosted app. Review the staged paths before committing. Never stage private/, local secrets or competition data.

~~~powershell
git init -b main
git add .github .streamlit/config.toml .dockerignore .gitignore .env.example *.py *.md *.txt *.bat Dockerfile docker-compose.yml src tests sql outputs reports notebooks docs
git diff --cached --name-only
git commit -m "Release Night Owl V8"
gh repo create Zippto_Night_Owl_V8 --public --source=. --remote=origin --push
$owner = gh api user --jq .login
$pdf = "https://raw.githubusercontent.com/$owner/Zippto_Night_Owl_V8/main/reports/Final_Report.pdf"
Invoke-WebRequest -Uri $pdf -OutFile "$env:TEMP\Zippto-report.pdf"
Start-Process "https://share.streamlit.io/"
~~~

Choose Create app, select the repository, branch main, entry app.py, and Python 3.12 under advanced settings. Deploy. Keep optional model credentials in the service's secret store only. For public use, leave external providers disabled unless rate controls and question privacy are addressed.

Open the assigned app URL and PDF link in a signed-out browser. Confirm that the dashboard shows 173,726 deliveries on first load, switching to Night shows 29,343 and the report renders four pages. Verify download permissions and memory limits before entering either URL in the submission form. No public links have been verified here.

## V8 release verification

The default Dockerfile builds the installed stage from Python 3.12 and the requirements files. RUNTIME optionally selects an existing compatible dependency image with the analyst account, writable private and .tmp directories and the same Python dependencies. The default path needs no previous Zippto image.

For an aggregate-only launch use the following in PowerShell.

~~~powershell
$env:ZIP_PTO_OFFLINE = "1"
docker compose up --build -d dashboard
Invoke-RestMethod http://127.0.0.1:8501/_stcore/health
~~~

Wait for the container health check to pass before opening the page. For the same mode on Streamlit Community Cloud add ZIP_PTO_OFFLINE = "1" in application secrets. Check city, band, week, experiment group and drill-down without uploading anything. Enable full mode only where the source download is allowed. Never commit a local secrets file.
