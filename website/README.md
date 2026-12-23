# FoodLabel AI — Website frontend

This is the HTML/CSS/JavaScript frontend for FoodLabel AI.

## Run locally
Open `index.html` in your browser, or use the VS Code Live Server extension.

## Deploy frontend on GitHub Pages
1. Create a GitHub repository.
2. Upload `index.html`, `style.css`, and `script.js` to the repository root.
3. Open repository **Settings → Pages**.
4. Under Build and deployment, choose **Deploy from a branch**.
5. Choose `main` and `/ (root)`, then Save.
6. Wait for GitHub Pages to publish the site.

## Important: backend not included
The frontend previews selected images and provides question suggestions, but actual OCR, ingredient analysis, and RAG answers require a separately deployed Python API. GitHub Pages cannot run Python/Tesseract/ChromaDB.

When a backend is deployed, set `API_BASE_URL` near the top of `script.js` to the backend's HTTPS URL. The backend should implement:
- `POST /scan` accepting multipart form field `file`
- `POST /ask` accepting JSON `{ "question": "..." }`
- JSON responses with `answer` and optional `sources`

The backend must allow CORS requests from your GitHub Pages domain. Never put private API keys in browser JavaScript.
