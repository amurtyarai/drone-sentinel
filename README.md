Run: `pip install -r requirements.txt && streamlit run app.py`. Tests: `pytest tests.py`. Experiment: `python eval.py`.
AI mode: set GEMINI_API_KEY (optional GEMINI_MODEL). Without it, a keyword fallback runs.
Deploy: push to GitHub, create an app on share.streamlit.io with app.py, add GEMINI_API_KEY under Secrets. Never commit the key.
