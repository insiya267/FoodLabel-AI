# FoodLabel AI — HTML, CSS and JavaScript website

This folder contains the four frontend files:
- `index.html` — page structure and content
- `style.css` — layout, colours, typography and responsive styles
- `script.js` — mobile menu, image preview, question prompts and API connection points
- `README.md` — setup and deployment instructions

## Preview locally
Open `index.html` in your browser, or use the VS Code Live Server extension.

## Publish with GitHub Pages
1. Create a GitHub repository (or open your existing website repository).
2. Upload these four files to the repository root. Keep their names exactly as shown.
3. Open **Settings → Pages** in your GitHub repository.
4. Under **Build and deployment**, select **Deploy from a branch**.
5. Choose the `main` branch and `/(root)`, then click **Save**.
6. Wait for GitHub Pages to publish the site. The Pages settings screen will show the live URL.

## Important: live backend is separate
GitHub Pages hosts the static website only. It cannot run the Python OCR, Tesseract, Sentence Transformers or ChromaDB code. The image picker currently previews an image locally; real scanning and evidence-based answers require a separately deployed Python API.

After deploying that API, edit the `API_BASE_URL` constant near the top of `script.js`, replacing the empty string with the backend's HTTPS URL. The API should implement:
- `POST /scan` — multipart/form-data with a `file` field
- `POST /ask` — JSON body such as `{"question":"What is tartrazine?"}`
- JSON responses with an `answer` field and optional `sources` array

The backend must enable CORS for your GitHub Pages domain. Never put private API keys in frontend JavaScript.
