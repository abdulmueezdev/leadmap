# LeadMap

> **Find high-value leads. Score them. Close deals.**

LeadMap is a brutalist sales intelligence platform that helps freelancers and small agencies discover, score, and reach out to local businesses that actually need help.

![LeadMap Screenshot](src/assets/images/screenshots/screenshot-dashboard.png)

## 🚀 Live Demo

**Frontend:** [https://leadmap-seven.vercel.app](https://leadmap-seven.vercel.app)

**Backend Health:** [https://leadmap-66lt.onrender.com/health](https://leadmap-66lt.onrender.com/health)

---

## ✨ Features

### Core Pipeline
- 🔍 **Scan** — Search any city for businesses in any niche (restaurants, roofers, dentists, etc.)
- 📊 **Score** — Automatic scoring based on pain signals:
  - No Website: +40 pts
  - Low Rating (< 4.0): +25 pts
  - Low Reviews (< 20): +22 pts
  - No Contact Form: +13 pts
- 📧 **Enrich** — Contact data, social presence, tech stack detection
- 🤖 **Draft** — AI-powered cold outreach email generation
- 📥 **Export** — Download leads as CSV with filters
- 🚫 **Suppress** — Exclude irrelevant businesses permanently

### Additional Features
- 📱 **Mobile Responsive** — Bottom navigation on mobile, sidebar on desktop
- 🎨 **Brutalist Design** — Bold borders, stark contrast, zero fluff
- 🔐 **Auth** — Supabase-powered login, signup, password reset
- ⚡ **Real-time** — Reactive UI with TanStack Query
- 🛡️ **Error Boundaries** — No white screens on crashes

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18 + Vite + Tailwind CSS |
| State | TanStack Query + React Context |
| Auth | Supabase Auth |
| Charts | Recharts |
| Backend | FastAPI (Python 3.11) |
| Database | PostgreSQL (Render) |
| Cache | Redis (Railway) |
| Hosting | Vercel (frontend) + Render (backend) |

---

## 🎨 Design System

**Brutalist White Theme**
- **Background:** `#FFFFFF`
- **Text/Borders:** `#0A0A0A` (thick 2px borders everywhere)
- **Primary:** `#E84040` (CTAs, active states)
- **Accent:** `#F5B000` (scores, signals, progress)
- **Success:** `#22C55E` (complete, online)

**Typography**
- **Headings:** Barlow Condensed (ExtraBold)
- **Labels:** Space Grotesk (Medium, uppercase)
- **Body:** Inter (Regular)

---

## 📁 Project Structure
```
leadmap/
├── backend/           # FastAPI backend
│   ├── app/
│   │   ├── api/       # REST endpoints
│   │   ├── core/      # Config, security
│   │   ├── services/  # Google Places API, scoring
│   │   ├── models/    # SQLAlchemy models
│   │   └── db/        # Database sessions
│   ├── requirements.txt
│   └── runtime.txt
│
├── src/               # React frontend
│   ├── components/    # Shared UI components
│   ├── pages/         # Route pages
│   ├── hooks/         # Custom React hooks
│   ├── lib/           # Utilities (CSV, API client)
│   ├── context/       # React contexts
│   └── assets/        # Fonts, images
│
├── public/            # Static files
├── index.html
├── package.json
├── vite.config.js
└── tailwind.config.js
```

---

## 🚀 Getting Started

### Prerequisites
- Node.js 18+
- Python 3.11+
- Git

### Frontend Setup
```bash
cd leadmap
npm install
npm run dev
# Open http://localhost:5173
```

### Backend Setup
```bash
cd leadmap/backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# API at http://localhost:8000
```

### Environment Variables
Create `.env` in frontend root:
```env
VITE_API_URL=http://localhost:8000
VITE_SUPABASE_URL=your-supabase-url
VITE_SUPABASE_ANON_KEY=your-anon-key
```

Create `.env` in backend root:
```env
DATABASE_URL=postgresql+asyncpg://...
REDIS_URL=redis://...
SUPABASE_URL=...
SUPABASE_JWT_SECRET=...
GOOGLE_PLACES_API_KEY=...
MOCK_DATA_MODE=true
```

## 🧪 Testing

### Manual Testing Checklist
- [x] Auth flow (login, signup, reset password)
- [x] Dashboard KPIs and charts
- [x] Mock scan from Discover page
- [x] Leads table search and filters
- [x] Lead detail with AI draft generation
- [x] Rules page simple/advanced mode
- [x] Suppression reactive updates
- [x] CSV export and download
- [x] Mobile responsive navigation
- [x] Error boundary fallback

## 🗺 Roadmap

| Phase | Feature | Status |
|---|---|---|
| 1 | Core UI + Mock Data | ✅ Complete |
| 2 | Backend + CORS + Auth | ✅ Complete |
| 3 | Real Google Places API | ⏳ Ready (needs billing) |
| 3 | Database Persistence | ⏳ Ready (needs migration) |
| 4 | Email Enrichment (Hunter.io) | 🔮 Future |
| 4 | Stripe Subscriptions | 🔮 Future |
| 5 | AI Email Personalization (OpenAI) | 🔮 Future |

## 🤝 Contributing
This is a solo project built with AI assistance. For questions or suggestions, open an issue.

## 📄 License
MIT License — feel free to fork and build your own version.

## 🙏 Acknowledgments
- Design inspired by brutalist web aesthetics
- Built with React, FastAPI, and Google Places API
- Deployed on Vercel and Render
