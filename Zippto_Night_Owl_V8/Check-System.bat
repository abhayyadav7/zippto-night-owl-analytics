@echo off
cd /d "%~dp0"
python --version
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -c "import streamlit,duckdb,pandas,polars,pyarrow,plotly,sqlglot,scipy,reportlab,psutil,xlsxwriter;print('Core libraries available')"
