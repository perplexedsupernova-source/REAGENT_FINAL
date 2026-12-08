# ReAgent — Django chemical inventory management

ReAgent is a Django web application for multi-institution chemical inventory management. It includes institution applications and approval, individual registration and approval, five role levels, department-scoped inventory, a shared chemical catalogue, storage locations, stock movement history, profile management, and an optional AI assistant.

## Technology

- Django 5.2 (Python 3.12)
- PostgreSQL for the deployed application
- Bootstrap 5, HTML, CSS and JavaScript
- Vercel native Django hosting (Python runtime)
- GitHub for source control and the initial database administrator workflow
- OpenAI API for AI chatbot answers (requires an API key)

SQLite is not used for the production deployment. PostgreSQL is required because the deployed service needs durable storage and concurrent access.

## Important before deployment

You need three hosted services/accounts:

1. GitHub — store the project source.
2. Vercel — deploy the Django application.
3. A managed PostgreSQL provider — for example Neon or Supabase. Vercel does not itself provide the PostgreSQL server; connect the provider's database URL to Vercel.

The chatbot requires an OpenAI API key. The rest of the application can run without it, but the assistant will show a configuration message until the key is added.

## Deploy without installing development software on your PC

### A. Create the production database

1. Create a PostgreSQL database with a managed provider such as https://neon.com/.
2. Copy the provider's pooled or direct PostgreSQL connection string. It must be a PostgreSQL URL beginning with `postgresql://` or `postgres://`.
3. Keep the URL private. Do not put it in a source file or commit it to GitHub.

### B. Upload this ZIP to GitHub

1. Download and extract `ReAgent.zip` on your computer.
2. Create a new empty GitHub repository named `ReAgent`.
3. Use GitHub's web interface to upload the extracted project files and folders to the repository root. Do not upload the outer wrapper folder as an extra nested project level; `manage.py`, `requirements.txt` and `vercel.json` should be at the repository root.
4. Commit the uploaded files to the `main` branch.

### C. Connect GitHub to Vercel

1. Sign in to Vercel and choose **Add New → Project**.
2. Import the ReAgent GitHub repository.
3. Keep the project root as the repository root. Vercel should automatically detect Django from `manage.py` and `requirements.txt`; leave the detected framework/build settings in place. The included `vercel.json` intentionally does not override Django's automatic routing or static-file handling.
4. Add these Environment Variables in Vercel Project Settings → Environment Variables:

| Variable | Value |
|---|---|
| `DJANGO_SECRET_KEY` | A long, random secret string. Generate one using a password manager. |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | `.vercel.app` (add your custom domain if you use one) |
| `DATABASE_URL` | Your managed PostgreSQL connection URL |
| `CSRF_TRUSTED_ORIGINS` | `https://YOUR-VERCEL-PROJECT.vercel.app` |
| `OPENAI_API_KEY` | Your OpenAI API key (optional, but required for AI answers) |
| `OPENAI_MODEL` | `gpt-4o-mini` (optional) |

5. Deploy. The homepage should load at the Vercel URL. Vercel's Django integration detects `manage.py` and the `WSGI_APPLICATION` setting, and serves collected static files.
6. Run the GitHub Actions initialization workflow described below. It creates and commits the initial Django migration files, applies migrations to PostgreSQL, and creates the first Website Admin.
7. After initialization, verify `https://YOUR-VERCEL-PROJECT.vercel.app/health/` returns a small JSON health response.

### D. Create the first Website Admin

The repository includes a manual GitHub Actions workflow named **Initialize ReAgent production database and Website Admin**. It generates and commits the initial migration files, applies them to PostgreSQL, and creates the initial platform administrator without putting credentials in source code.

1. In GitHub, open the repository → Settings → Secrets and variables → Actions.
2. Add these repository secrets:
   - `DJANGO_SECRET_KEY` — same secret used in Vercel.
   - `DATABASE_URL` — same PostgreSQL connection URL used in Vercel.
   - `BOOTSTRAP_ADMIN_USERNAME` — desired admin username.
   - `BOOTSTRAP_ADMIN_EMAIL` — admin email.
   - `BOOTSTRAP_ADMIN_PASSWORD` — a strong unique password.
3. Open the **Actions** tab.
4. Select **Initialize ReAgent production database and Website Admin**.
5. Choose **Run workflow** on the `main` branch.
6. Wait for the workflow to finish successfully. It will commit the initial migration files to GitHub, which triggers a Vercel redeployment. Then sign in to `/accounts/login/`.

Do not share the admin password or database URL in chat, source code, screenshots, or public issues.

## Roles and approval rules

- **Website Admin:** platform-wide access; approves or rejects institution applications.
- **Admin:** manages the users, departments, inventory and storage of their institution; approves individual registrations.
- **Institution Head:** views the institution's inventory and history; can assign permitted operational roles (Student / Inventory Staff).
- **Inventory Staff:** adds and manages stock only in their assigned department.
- **Student:** read-only access to their assigned department's inventory.

New individual registrations default to Student and remain inactive until approved by their institution's Admin. The initial institution Admin is created with a General department and is activated only after the Website Admin approves the institution.

## AI assistant

The chatbot is available to signed-in, approved users. It sends the user's question and only the inventory rows that user is authorized to see to the OpenAI API. It does not replace Safety Data Sheets (SDS), institutional safety procedures, or qualified safety advice. Never use chatbot output as the sole source for chemical handling, storage compatibility, or emergency response decisions.

## Local development (optional)

Local development is not required for the GitHub/Vercel workflow. If a developer later wants to run the app locally, install Python 3.12, create a virtual environment, install `requirements.txt`, and run migrations. When `DATABASE_URL` is absent, Django uses `db.sqlite3` for local convenience. When `DATABASE_URL` is present, Django uses PostgreSQL.

```bash
python -m venv .venv
# activate the virtual environment
pip install -r requirements.txt
python manage.py makemigrations accounts inventory
python manage.py migrate
python manage.py runserver
```

## Current scope and operational notes

- Institution and individual registration/approval.
- User role and department assignment.
- Role-scoped inventory listing and chemical search by name/CAS/department.
- Shared chemical catalogue with CAS number, formula, molecular weight and hazard notes.
- Department storage locations.
- Stock add/remove/adjust with atomic quantity update and transaction history.
- Inventory record edits and archive (archive preserves the transaction history).
- Profile editing.
- Django admin interface for trusted platform administrators.
- AI assistant integration when `OPENAI_API_KEY` is configured.

Before inviting real users, verify the deployed build and run end-to-end tests using your actual Vercel project and PostgreSQL provider. Configure database backups, monitoring, rate limits, and a formal security review. Chemical safety data should be verified against current manufacturer SDS documents.
