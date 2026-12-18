# 🚚 EcoRoute: Demand Forecasting and Low-Emission Delivery Routing

FastAPI backend, Streamlit dashboard, animated Folium maps, hybrid NSGA-II routing.

## Features
- Weekly demand forecasting (Naive, Moving average, SARIMA, Prophet, with log variants)
- Two-objective vehicle routing (cost and CO₂): NSGA-II + Clarke-Wright seeding + 2-opt
- Animated routes with moving vehicles, dark mode, driver sheet download
- Comparison with three baselines, multi-seed stability test, fleet planning
- REST API with interactive docs at `/docs`

## 1. Run it in VS Code
Install [Python 3.12](https://www.python.org/downloads/) (on Windows tick **Add Python to PATH**)
and VS Code with the **Python** extension. Unzip, then **File > Open Folder > ecoroute**, then **Terminal > New Terminal**.

Windows:

    py -3.12 -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python run.py

macOS / Linux:

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python run.py

The dashboard opens at http://localhost:8501 and the API docs are at http://127.0.0.1:8000/docs.
Press Ctrl+C to stop. The map needs an internet connection.
You can also press **F5** after choosing the `.venv` interpreter (Ctrl+Shift+P > Python: Select Interpreter).

## 2. Use the real Olist data
Without it the app runs in **demo mode with synthetic data**.

1. Download https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce (free account).
2. Unzip the CSV files directly into `data/olist/`.
3. Stop the app and start it again.

The data is not committed to Git.

## 3. Put it on your GitHub
1. Install [Git](https://git-scm.com/downloads), then restart VS Code.
2. On github.com press **New repository**, name it `ecoroute`, and do **not** add a README, .gitignore or licence.
3. In the VS Code terminal (use your own name, email and username):

        git config --global user.name "Your Name"
        git config --global user.email "you@example.com"
        git init
        git add .
        git commit -m "EcoRoute: forecasting and green vehicle routing"
        git branch -M main
        git remote add origin https://github.com/YOUR-USERNAME/ecoroute.git
        git push -u origin main

4. A browser window may ask you to sign in to GitHub. Approve it and refresh the repository page.

Later changes: `git add .`, `git commit -m "what changed"`, `git push`.

## Tests

    .venv\Scripts\python -m pytest          (Windows)
    .venv/bin/python -m pytest              (macOS / Linux)

## Layout
    backend/    data, forecasting, routing, API
    frontend/   Streamlit app and Folium maps
    tests/      automated tests
    research/   the original Colab notebook, kept for reference
