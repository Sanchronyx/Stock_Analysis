# Local development on Windows

Use Python 3.12 and Node with npm. Run the commands from the project root in PowerShell. Keep the root `.env` private. Flask requires `SECRET_KEY`. Set a separate `JWT_SECRET_KEY` for authentication. Keep existing keys stable for existing sessions.

## Backend

Choose a fresh directory outside the repository. Use the same PowerShell session for these commands.

```powershell
$envDir = Join-Path $env:LOCALAPPDATA "StockAnalysis\python312"
py -3.12 -m venv $envDir
$python = Join-Path $envDir "Scripts\python.exe"
& $python -m pip install -r backend/requirements.txt
& $python -m pip check
& $python backend/app.py
```

Visit http://127.0.0.1:5000/api/health. The AI flag indicates local agent initialization. It does not check API credits or retrieval availability. Restart after changing settings or resolving an initialization failure.

## Optional Gemini and retrieval

Use `backend/requirements-ai.txt` instead of the base requirements for Gemini. Set `GEMINI_API_KEY` and choose a model enabled for the project with `GEMINI_MODEL`. Check project quotas before live calls. Keep private data out of prompts. To disable agent startup, set `$env:SKIP_RAG_INIT = "1"` before launching.

The optional `backend/requirements-rag.txt` includes the Gemini packages plus Chroma and local embeddings. Allow space for PyTorch and a first-use model download. Test with a separate empty vector store before using existing indexes.

## Frontend

In a second terminal, run `Set-Location frontend`. In a fresh checkout run `npm.cmd ci` once. It replaces node_modules, so use a separate copy when preserving an existing install. Run `npm.cmd run dev` and open http://localhost:5175. Vite proxies /api to the local backend. For a production build run `npm.cmd run build` and configure the deployment to forward /api to Flask.

## Regression checks

In a disposable copy with only the Python source trees (backend, config, database, ai_system and Tests), run the following command. App imports may create local databases, caches and logs. The Gemini test uses mocked external responses and skips when the SDK is absent.

```powershell
& $python -m unittest discover -s Tests -p test_service_startup.py
```
