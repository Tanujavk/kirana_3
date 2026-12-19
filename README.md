# Kirana Store Credit & Stock Manager (flat layout, Django)

## Run locally (SQLite)
    pip install -r requirements.txt
    ADMIN_USER=owner ADMIN_PASS=pick-one python bootstrap.py
    python manage.py runserver
    python manage.py test tests

## Run with Supabase (Postgres)
    cp .env.example .env   # fill SUPABASE_DB_* from Dashboard > Connect > Session pooler; set a real SECRET_KEY
    docker compose up --build      # bootstrap.py creates tables, enables RLS, creates the owner
The Django app talks to Supabase Postgres directly. The publishable key is NOT used: it only opens the REST API,
and bootstrap.py turns on Row Level Security so that API returns nothing. Never put the secret/service_role key in this project.

## Known limits (read these)
- No migrations: flat layout forbids the migrations/ folder. bootstrap.py uses syncdb, which creates tables but NEVER alters them.
  Changing a model later means manual ALTER TABLE. Move to a normal Django package before v2.
- Single owner, no public registration (anyone registering on a ledger app is a hole). Create users via bootstrap.py.
- Reports are CSV (Excel opens it). PDF = browser Print on the statement page.
- WhatsApp/SMS open a pre-filled link; nothing is sent automatically. Assumes Indian +91 numbers.
- Credit and payment entries are immutable; fix mistakes with a new entry. Stock inward/outward ledger is NOT built: edit Qty on the product.
- No CI file: GitHub Actions requires .github/workflows/, which a flat zip cannot hold.
