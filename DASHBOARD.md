# Staff workspace and analytics

The React staff workspace is served at `/dashboard`; Django Admin remains at `/admin/`. The workspace uses the existing Django session and CSRF cookie. It is a live database client: catalog edits, order transitions, customer history, the audit log, and analytics all come from PostgreSQL. The storefront stays at `/e-plant-shopping-app/`.

## Setup and permissions

After migration, run `backend/.venv/bin/python backend/manage.py setup_staff_roles`. A superuser can then assign an existing `is_staff` account to a group in Django Admin. The command is idempotent and resets each group's permissions to its listed scope. Group membership is managed only through Django Admin by a superuser; the dashboard has no role assignment API. Django Admin's User editor is also restricted to superusers.

| Group | Workspace access |
| --- | --- |
| Administrator | All workspace sections and staff actions; no user or role editing in the workspace |
| Catalog manager | Products, images, categories, inventory, and publication status |
| Order manager | Orders, allowed fulfillment transitions, and read-only customer history |
| Analyst | Aggregate analytics and pseudonymous journeys; no customer contact data |

Every dashboard API checks the relevant Django model permission. A staff flag without a permitted group does not expose a section. The activity log is available to the Administrator role. Catalog changes, image changes, category changes, and order status changes record actor, time, target, action, and a summary without credentials or delivery details.

The catalog editor supports draft, published, and archived products. Only published products appear in the storefront. Archiving retains products and historical order snapshots; deletion is deliberately absent. New images must be JPEG, PNG, or WebP, no larger than 5 MB, at least 100 × 100 pixels, and at most 24 million pixels. The server inspects the image content and requires alt text. The first image in the ordered list is primary. Product prices use nonnegative USD `Decimal` values with two decimal places. Fulfillment transitions use the existing transaction rules; cancelling an eligible order restores current product inventory once. Payment remains `unpaid` for this demo store.

## Tracking and privacy

First-party tracking requires an explicit visitor choice. The consent banner and preferences control can turn collection on or off. Do Not Track and Global Privacy Control suppress collection. `POST /api/analytics/delete/` deletes the current pseudonymous analytics session and its events; declining consent also deletes it. A signed HttpOnly analytics cookie is separate from Django's authentication cookie, expires after 30 minutes, and is renewed only for active sessions. Logout and account switching clear that session identity. No fingerprinting or replay is used.

Browser event types are `page_view`, `product_view`, `search_performed`, `category_selected`, `add_to_cart`, `remove_from_cart`, and `checkout_started`. A successful registration and order creation are recorded only by Django, and only when a consented observed session exists. Browser requests cannot submit order success, user IDs, contact data, revenue, or arbitrary properties. Search records query length and result count, not the query. Campaign source, medium, and campaign are allowlisted strings; raw URLs and form values are not stored. The server validates references, batch size, content type, and event IDs, rate limits ingestion, and deduplicates retries. Browser events remain untrusted observations, including cart and checkout intent.

`ANALYTICS_ENABLED`, `ANALYTICS_RETENTION_DAYS` (default 90), `ANALYTICS_EXCLUDE_IPS`, and `ANALYTICS_EXCLUDE_USER_IDS` are configured in `backend/.env`; see its example. Staff traffic is excluded. Schedule `backend/.venv/bin/python backend/manage.py purge_analytics` daily. This removes sessions older than the retention window and their events. If a browser blocks cookies or requests, consent is withheld, delivery fails, or a visitor changes devices, reports will be incomplete. The system does not infer that every unfinished cart was permanently abandoned.

## Metric definitions

All date selectors use inclusive UTC calendar dates. The selected **session cohort** consists of observed sessions starting in that range. Event metrics below use events from that cohort that also occurred in the range. This makes old sessions that continue into the range ineligible. All percentages return no value when the denominator is zero.

| Metric | Definition |
| --- | --- |
| Observed sessions | Number of consented session IDs in the cohort |
| Product views | Count of observed `product_view` events |
| Sessions adding to cart | Distinct cohort sessions with an observed `add_to_cart` event |
| Checkout starts | Count of observed `checkout_started` events |
| Created orders | Database orders created in the date range by non-staff, non-excluded customers; independent of consent |
| Observed order sessions | Distinct cohort sessions with a server-authored `order_created` event in the range |
| Session-to-order conversion | Observed order sessions ÷ observed sessions × 100; this is an observed-session measure, not all-order conversion |
| Created demo order value | Sum of `subtotal` for unpaid database orders in the range; never collected revenue |
| Paid revenue | Zero while the only supported payment state is unpaid; no payment verification is implemented |
| Top viewed products | Ten product IDs with the most observed product-view events in the range |
| Top entry pages and sources | Counts of cohort sessions grouped by their first recorded route or allowlisted campaign source; missing source is `direct / unknown` |
| Daily sessions and orders | UTC start-date count of cohort sessions and creation-date count of database orders |

The product-to-order funnel uses the same eligible session cohort and event window. It requires `product_view` → `add_to_cart` → `checkout_started` → server-authored `order_created` in that order within each session. Other events may occur between steps. The first step percentage divides by all eligible sessions; each later step divides by the preceding step's session count. Drop-off is 100 minus that step percentage. This funnel differs from the overall observed session-to-order conversion because it requires the complete product sequence.

Common paths count the first four observed commerce steps in each session, collapsing immediate repeats. Selecting a path filters the paginated session explorer. A session's timeline is chronological and paginated; gaps between event timestamps represent time between observations, not continuous attention. An order ID appears only for a verified server-associated event.

## API and operations

Dashboard endpoints are under `/api/dashboard/`: `me/`, `products/`, `products/bulk/`, product detail and image actions, `categories/`, `orders/`, order status, `customers/`, `activity/`, `analytics/`, `analytics/funnel/`, `journeys/sessions/`, session detail, and `journeys/paths/`. Lists are server paginated; customer order history and session timelines are paginated. The date range accepts `from` and `to` ISO dates, at most 366 inclusive days. The browser keeps the selected workspace section and date range in the URL.

For a production deployment, serve the built `/dashboard` route from `dist/index.html` and preserve the request URL. Keep `/api/` on the same HTTPS origin for session and CSRF cookies. GitHub Pages alone cannot host the Django API, analytics database, or same-origin staff authentication.

## Verification and limits

`python backend/manage.py test shop`, `check`, migration checks, `npm test`, `npm run lint`, and `npm run build` are the project gates. Backend tests cover unauthorized access, role boundaries, CSRF, catalog edits and archiving, invalid prices and uploads, image ordering, stock restoration, event validation and deduplication, ordered funnels, unpaid revenue separation, retention, and logout identity rotation. Browser tracking is best-effort and can be incomplete. There is no payment processor, no paid-order state, and no production traffic in a fresh local database.
