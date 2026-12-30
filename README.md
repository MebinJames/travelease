# TravelEase - AI Group Travel Itinerary

Modern AI-powered travel planner that generates itineraries based on "vibes" extracted from images using EfficientNet and clustering places using K-Means.

## Features
- **Vibe Extraction**: Upload images to define the mood (Beach, Historic, Urban, etc.).
- **Smart Clustering**: Groups nearby places into daily itineraries.
- **Bento Grid UI**: Stylish, modern interface.

## Setup

### Prerequisites
- Node.js
- Python 3.8+

### Installation

1.  **Frontend**:
    ```bash
    npm install
    ```

2.  **Backend**:
    ```bash
    pip install -r backend/requirements.txt
    ```

3.  **Environment variables**: copy `.env.example` to `.env` and fill in your keys.
    ```bash
    cp .env.example .env
    ```

Working on this with someone else? See [CONTRIBUTING.md](CONTRIBUTING.md).

## Running the App

1.  **Start Backend**:
    ```bash
    cd backend
    uvicorn main:app --reload
    ```
    Server runs on `http://localhost:8000`.

2.  **Start Frontend**:
    ```bash
    npm run dev
    ```
    App runs on `http://localhost:5173`.

See **DEMO.md** for the demo trip (no API keys needed) and the weather rerouting.

## Architecture
- **Frontend**: React, Vite, Tailwind CSS, Framer Motion.
- **Backend**: FastAPI, PyTorch (EfficientNet), Scikit-Learn (K-Means), Overpass API.

## Changelog
- **2026-07-01**: Updated backend files and dependencies.
    - Modified: `backend/geo_engine.py`, `backend/main.py`, `backend/ml_engine.py` — improvements to POI fetching, weather-aware routing, and vibe extraction.
    - Requirements: added `timm`, `open-clip-torch`, `google-genai`, `googlemaps`, and `ortools` to `backend/requirements.txt` to reflect new imports used by the backend.

Install updated backend dependencies:
```bash
pip install -r backend/requirements.txt
```
