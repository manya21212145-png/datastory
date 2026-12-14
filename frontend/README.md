# DataStory — Frontend

Next.js 16 (App Router) · React 19 · TypeScript · Tailwind CSS 4 · Supabase Auth

```bash
cp .env.example .env.local   # then add your Supabase URL and publishable key
npm install
npm run dev                  # http://localhost:3000
```

| Path | What it is |
|---|---|
| `src/app/page.tsx` | Landing page |
| `src/app/(auth)/*` | Sign up, sign in, forgot / reset password |
| `src/app/auth/callback/route.ts` | Handles links from Supabase emails |
| `src/app/dashboard/*` | Signed-in workspace (sidebar + pages) |
| `src/proxy.ts` | Refreshes the session and protects `/dashboard` (Next 16's replacement for middleware) |
| `src/lib/api.ts` | Calls the FastAPI backend with the user's access token |
