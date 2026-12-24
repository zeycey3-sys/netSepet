# netSepet

**An AI-powered grocery shopping assistant that helps users build budget-aware shopping baskets.**

netSepet is a web application that transforms natural-language shopping requests into structured product lists, finds matching products and compares prices to help users plan their grocery shopping within a given budget.

## How It Works

1. **User Input:** Users enter their shopping lists in natural language, including product names, quantities, brands and specific requirements.
2. **AI-Powered Parsing:** Google Gemini API interprets complex shopping requests and extracts structured information such as product names, quantities, units, brands and features.
3. **Product Matching:** The parsed items are converted into search queries and passed to the backend matching process.
4. **Price Comparison:** The application searches for matching products and compares available prices using market data, including the official Market Fiyatı data source.
5. **Basket Optimization:** The backend uses matched products and their prices to help create a shopping basket that fits the user's budget.

The backend can also use local parsing for simpler inputs and as a fallback if Gemini parsing is unavailable.

## Key Features

- Natural-language shopping list input
- AI-assisted product and quantity extraction
- Product matching and filtering
- Price comparison across supported market sources
- Budget-aware shopping basket planning
- Official Market Fiyatı data integration

## Technology Stack

| Component | Technologies |
|---|---|
| Frontend | Next.js, React |
| Backend | Python, FastAPI |
| AI Integration | Google Gemini API |
| Data Source | Official Market Fiyatı data |

## Project Structure

- `app/` – Next.js application
- `backend/` – FastAPI backend and API endpoints
- `public/` – Static frontend assets
- `services/` – Supporting application services
- `utils/` – Utility functions

## Getting Started

### Prerequisites

- Node.js and npm
- Python 3
- Google Gemini API key

### 1. Clone the repository

\`\`\`bash
git clone https://github.com/zeycey3-sys/netSepet.git
cd netSepet
\`\`\`

### 2. Set up the backend

\`\`\`bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
\`\`\`

Create a `.env` file inside the `backend/` directory:

\`\`\`env
GEMINI_API_KEY=your_api_key_here
\`\`\`

Start the backend:

\`\`\`bash
uvicorn main:app --reload
\`\`\`

### 3. Set up the frontend

Open a new terminal in the project root:

\`\`\`bash
npm install
npm run dev
\`\`\`

The frontend development server will display its local address in the terminal.

## Security

Keep API keys and credentials in local environment files. Never commit secrets to the repository.

## Project Goal

netSepet aims to make grocery shopping more practical by combining AI-powered natural-language understanding, product matching and price comparison in a budget-aware shopping experience.
