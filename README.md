# Paradise Nursery

“A little green. A different feeling.” A React and Vite storefront with a Django REST API and PostgreSQL database. The homepage and catalog use the original 26 plants and five collections. Customer accounts, personal carts, delivery addresses, and unpaid demo orders are backed by PostgreSQL.

## Requirements

- Node.js 20 or newer and npm
- Python 3.12
- PostgreSQL 16 with `initdb`, `pg_ctl`, `psql`, and `createdb` on `PATH`

The Python versions in `backend/requirements.txt` are pinned. No payment processor is connected.

## Local setup

From the repository root:

```sh
cp .env.example .env
cp backend/.env.example backend/.env
python3.12 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
backend/scripts/local-postgres.sh
backend/.venv/bin/python backend/manage.py migrate
backend/.venv/bin/python backend/manage.py seed_catalog --demo-stock 20
backend/.venv/bin/python backend/manage.py setup_staff_roles
npm ci
```

`--demo-stock 20` is **only for a local demonstration**. The seed command without it imports products with zero stock until staff enter real inventory in Django Admin. Rerunning the command updates catalog names, descriptions, prices, categories, and original image paths without overwriting staff-managed stock. It does not delete staff-added products.

Start two terminals from the repository root:

```sh
backend/.venv/bin/python backend/manage.py runserver 127.0.0.1:8003
```

```sh
npm run dev
```

Open [http://127.0.0.1:5177/e-plant-shopping-app/](http://127.0.0.1:5177/e-plant-shopping-app/). Vite proxies `/api/` to Django on port 8003. Both `.env.example` files use these ports. Change `VITE_API_PROXY_TARGET`, `DJANGO_CSRF_TRUSTED_ORIGINS`, and `FRONTEND_ORIGIN` together if you use others. Local PostgreSQL uses trust authentication **only on 127.0.0.1** in the ignored `backend/.local` data directory. Stop it with:

```sh
pg_ctl -D backend/.local/pgdata stop
```

Create a superuser for Django Admin at `/admin/`:

```sh
backend/.venv/bin/python backend/manage.py createsuperuser
```

The staff workspace is at [http://127.0.0.1:5177/dashboard](http://127.0.0.1:5177/dashboard). Assign existing staff accounts to one of the four dashboard groups in Django Admin as a superuser. Merely setting `is_staff` does not grant dashboard access. `setup_staff_roles` updates group permissions to the exact documented sets and can be rerun. See [DASHBOARD.md](DASHBOARD.md) for role boundaries, analytics definitions, and operations.

During development, verification and password-reset links are written to the Django server console. The UI and API do not expose the raw links. To send real email in deployment, configure SMTP in `backend/.env` or deployment environment.

## Checks

```sh
backend/.venv/bin/python backend/manage.py check
backend/.venv/bin/python backend/manage.py makemigrations --check --dry-run
backend/.venv/bin/python backend/manage.py test shop
npm run lint
npm test
npm run build
```

The Django suite creates a temporary PostgreSQL test database. The local `paradise` role created by `initdb` can create it. The frontend production build is in `dist/`.

## Shopping behavior

Products, category membership, stock, and prices come from the API. Product IDs remain stable; a plant in two collections appears once in all plants and once per cart. Catalog search, category and price filters, sort order, and pagination run on the server. Committed filters are reflected in the URL. The homepage retains its editorial composition, and the catalog keeps the compact filter sidebar and mobile filter drawer.

A guest cart is stored in browser local storage. On registration or sign-in, it is merged into the personal database cart by product ID. Quantities are combined up to current stock; unavailable or excess quantities are reported. A UUID import key makes retries safe. Guest data is cleared only after a successful merge. Once signed in, the server cart is authoritative. Sign-out clears private client state.

Checkout requires a session and a saved or newly entered delivery address. The review labels the order as an **unpaid demo order**. The server rereads price and stock, locks relevant rows in PostgreSQL, computes the USD subtotal with `Decimal`, snapshots product and delivery details, decrements stock, and clears the cart in one transaction. A per-user UUID idempotency key protects against repeated submissions. Fulfillment status and payment status are separate; only staff can change fulfillment status in Django Admin, subject to allowed transitions.

## API

All API URLs are relative to the same origin under `/api/`. JSON is returned throughout. The browser sends the HttpOnly session cookie and the `csrftoken` cookie value as `X-CSRFToken` on writes. Call `GET /api/auth/session/` first to obtain a CSRF cookie. Customer endpoints derive the user from the session. Anonymous writes, including registration, login, and password reset, require CSRF.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/auth/session/` | Current user, or `null`; sets CSRF cookie |
| POST | `/auth/register/`, `/auth/login/`, `/auth/logout/` | Session account lifecycle |
| PATCH | `/auth/profile/` | Update first and last name |
| POST | `/auth/password/change/` | Change password with current password |
| POST | `/auth/password/reset/`, `/auth/password/reset/confirm/` | Request generic response; consume single-use reset token |
| POST | `/auth/email/verify/resend/`, `/auth/email/verify/confirm/` | Email verification |
| POST | `/auth/email/change/`, `/auth/email/change/confirm/` | Verify a new address before replacing the old one |
| GET | `/categories/` | Collections |
| GET | `/products/`, `/products/<slug>/` | Active products and product details |
| GET, POST | `/cart/` | Read or add to personal cart |
| PATCH, DELETE | `/cart/items/<product_id>/` | Set quantity or remove item |
| POST | `/cart/merge/` | Idempotent guest-cart import |
| GET, POST | `/addresses/` | List and create owned addresses |
| PATCH, DELETE | `/addresses/<id>/` | Edit and remove owned address |
| GET | `/checkout/quote/` | Current cart prices and stock issues |
| POST | `/checkout/` | Create an unpaid demo order |
| GET | `/orders/`, `/orders/<uuid>/` | Owned order history and snapshots |

`GET /products/` accepts `q`, repeated `category`, `min`, `max`, `sort` (`default`, `name`, `price-asc`, `price-desc`), `page`, and `page_size` (maximum 48). It returns `count`, `page`, `page_size`, and `results`. `POST /cart/` takes `product_id` and positive integer `quantity`; `PATCH /cart/items/<id>/` takes positive integer `quantity`. `POST /cart/merge/` takes `import_key` (UUID) and `items: [{id, quantity}]`. `POST /checkout/` takes `idempotency_key` (UUID) plus either `address_id` or `delivery_address` with `recipient_name`, `line1`, `city`, `region`, `postal_code`, and two-letter `country`. Errors include an `error` string and use 400, 403, 404, 409, or 429 as appropriate. No endpoint accepts a customer-supplied user ID or a trusted product price.

## Production configuration

Deploy `dist/` under `/e-plant-shopping-app/` and serve `/dashboard` and `/dashboard/` from the same `dist/index.html` without changing the browser URL. Reverse proxy `/api/` and `/admin/` to Django on the **same HTTPS origin**. Serve Django static files from `backend/staticfiles/` after `collectstatic`, and uploaded images from `backend/media/`. The Vite `base` remains `/e-plant-shopping-app/`, so image and bundle paths retain the repository subpath. Storefront navigation uses query routes; the dashboard needs the additional `/dashboard` rewrite.

Set `DJANGO_DEBUG=0`, a generated `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, PostgreSQL connection values, `FRONTEND_ORIGIN`, and SMTP values. Production enables Secure and HttpOnly session cookies, Secure CSRF cookies, HTTPS redirect, and HSTS. Behind a trusted reverse proxy, set `DJANGO_TRUST_PROXY_SSL=1` only after the proxy overwrites `X-Forwarded-Proto`. Use a non-trust PostgreSQL authentication method and restrict database access. Configure a daily `purge_analytics` job for the retention setting. The application does not provide payment, tax, shipping rates, or email delivery without external SMTP configuration.

GitHub Pages can serve the static build under the existing subpath, but it cannot host the Django API or provide the required same-origin session setup by itself. A working full-stack deployment needs hosting with a reverse proxy and PostgreSQL. The former static-only `gh-pages` deployment command was removed to avoid implying that a full-stack deployment is available on GitHub Pages.

See [ASSETS.md](ASSETS.md) for the storefront image sources.
