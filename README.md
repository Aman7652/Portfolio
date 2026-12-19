# Dataloom — From raw data to clear decisions.

Portfolio and freelance platform for **Aman Kesarwani** (Data Analyst & Data Engineer · Jaipur, India · Remote).  
Live domain: `https://aman-dataloom.vercel.app`

---

## 1. Run on Localhost

### Step 1: Create & activate a virtual environment
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Step 2: Configure environment variables
Copy `.env.example` to `.env` and fill in your keys (note: even before adding Supabase keys, the public site runs locally using the fallback `data/*.json` files):
```bash
cp .env.example .env
```

### Step 3: Start the Flask server
```bash
python3 app.py
```
Open **[http://127.0.0.1:5050](http://127.0.0.1:5050)** in your browser.
- Public Portfolio: `http://127.0.0.1:5050/`
- Leave a Review (shareable): `http://127.0.0.1:5050/leave-review`
- Admin CMS: `http://127.0.0.1:5050/admin`

---

## 2. Supabase CMS & Storage Setup (One-Time)

1. In your Supabase project, open **SQL Editor** and run `scripts/supabase_cms.sql`.
   - Creates `services`, `projects`, `certificates`, `writing_samples`, and `reviews` tables.
   - Enables Row Level Security (public reads published/approved rows only; only `ADMIN_EMAIL` can write).
   - Creates `portfolio-media` and `project-files` Storage buckets.
2. In **Supabase → Authentication → Users**, create your admin user (`amankesarwani0928@gmail.com`) with a strong password.
3. Seed Supabase once from the local JSON files:
   ```bash
   python3 scripts/seed_supabase.py
   ```

---

## 3. Vercel Deployment Checklist

1. Push your repository to GitHub (`.env` is gitignored).
2. Import the repository in **Vercel**.
3. Add these Environment Variables in **Vercel → Settings → Environment Variables**:
   - `SECRET_KEY`
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`
   - `SUPABASE_SERVICE_KEY`
   - `ADMIN_EMAIL` (`amankesarwani0928@gmail.com`)
   - `RESEND_API_KEY`
   - `CONTACT_FROM_EMAIL`
   - `CONTACT_TO_EMAIL`
4. Deploy and verify:
   - `/` loads Services, Featured Case Studies, Tech Stack, Filterable Projects, Reviews, Writing Samples, Experience, Certifications, FAQ, and Contact.
   - `/admin` logs in via Supabase Auth and edits live content without code changes.
   - `/sitemap.xml` and `/robots.txt` return `200 OK` with `https://aman-dataloom.vercel.app`.
