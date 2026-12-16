# Multi-Agent AI Orchestration — Frontend

React 18 + TypeScript + Vite + Tailwind CSS dashboard for the Multi-Agent AI Orchestration System.

## Local Development

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

## Vercel Deployment

1. Import the `mohitt-choudhary/multi-agent-ai-orchestration` repository in Vercel.
2. Set **Root Directory** to `frontend`.
3. Set **Framework Preset** to `Vite` (`npm run build`, output directory `dist`).
4. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://multi-agent-ai-orchestration.onrender.com`
5. Deploy, then add your Vercel domain to `CORS_ORIGINS` in the Render Dashboard.
