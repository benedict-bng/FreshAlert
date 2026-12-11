# FreshAlert – Smart Expiry & Food Waste Management System

Built for **Liz MiniMart**. React + Django REST Framework + SQLite.

Scope: login, dashboard, add product/stock batch, inventory with search and filters, automatic expiry alerts, discount/dispose/sold/removed/donated actions, two to three analytics charts, and settings (categories + warning period).
Deliberately left out: PDF reports, email notifications, barcode scanning, AI predictions.

## Run it

You need Python 3.10+ and Node 18+.

### 1. Backend (terminal 1)

```bash
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1         # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py makemigrations inventory
python manage.py migrate
python manage.py seed_demo        # creates manager / manager123 and sample stock
python manage.py runserver
```

API runs at http://127.0.0.1:8000/api/ (admin at /admin/ if you create a superuser with `python manage.py createsuperuser`).

### M-Pesa checkout (sandbox)

After a customer enters their Kenyan M-Pesa phone number and selects **Pay with M-Pesa**, the backend requests an STK Push. The customer should check that phone and enter their M-Pesa PIN to approve the payment. The checkout is sandbox-only and requires Daraja sandbox credentials; set these environment variables before starting Django:

- `MPESA_CONSUMER_KEY`
- `MPESA_CONSUMER_SECRET`
- `MPESA_PASSKEY`
- `MPESA_CALLBACK_URL` — a publicly reachable HTTPS URL ending in `/api/payments/callback/` (localhost alone cannot receive Daraja callbacks)

The sandbox shortcode defaults to `174379`. Use a Daraja sandbox test number. Sandbox mode does not send prompts for live payments; production payments require production Daraja credentials and a separately configured production integration.

### 2. Frontend (terminal 2)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and sign in with **manager / manager123**.
The Vite dev server proxies `/api` to Django, so no CORS setup is needed.

## Project layout

```
backend/
  config/                 settings, urls
  inventory/
    expiry.py             pure expiry rules (Days Remaining, status)
    models.py             Category, Product, StockBatch, StockAction, ShopSettings
    services.py           record_action(): applies an action and logs it
    serializers.py        computed fields: days_remaining, status, at_risk_value
    views.py              API views, alerts, dashboard, reports
    management/commands/seed_demo.py
frontend/src/
  pages/                  Login, Dashboard, Inventory, AddStock, ExpiryAlerts, Actions, Reports, Settings
  components/             Sidebar, Navbar, DashboardCards, InventoryTable, StockForm,
                          ExpiryTable, ActionForm, AnalyticsCharts, Modal, StatusBadge
```

## API

| Endpoint | Purpose |
| --- | --- |
| `POST /api/auth/login/` | Get a token |
| `GET/POST /api/products/` | Products |
| `GET/POST /api/batches/` | Batches (`?search=&category=&status=`) |
| `GET /api/alerts/` | At-risk batches, most urgent first |
| `GET/POST /api/actions/` | Action history / record an action |
| `GET /api/dashboard/` | Dashboard statistics |
| `GET /api/reports/` | Analytics |
| `GET/POST/DELETE /api/categories/` | Categories |
| `GET/PUT /api/settings/` | Shop name and warning days |

## Key design decisions (good to explain in your presentation)

1. **Expiry lives on the batch, not the product.** Two deliveries of the same milk with different expiry dates are tracked separately.
2. **Status is computed, never stored.** `Days Remaining = Expiry Date - Today`, so it can never go stale. Rules: below 0 Expired, 0 Expires today, 1 to N days Expiring soon, otherwise Safe (N is configurable in Settings, default 7).
3. **At-risk value = quantity remaining x cost per unit.**
4. **Actions are an audit log.** Recording one updates the batch (stock reduced, or price lowered for a discount) and writes a `StockAction` row, inside a database transaction.
5. **Waste** counts Removed and Disposed at cost. Donated is tracked separately, and Sold/Discounted are not waste.

## Demo script

1. Log in as `manager`.
2. Dashboard: point out the at-risk count and value.
3. Expiry Alerts: find **Brookside Milk 500ml (MIL-023)**, 2 days left, 20 bottles, KSh 1,100 at risk.
4. Click **Take action**, choose Discounted, set a lower price, save.
5. Actions & Waste: the discount appears in the history.
6. Reports: show the charts. Dispose of the expired bread from Alerts first to show the waste figures change.

The sample data is created relative to today's date, so alerts are always current.
To reset the demo: delete `backend/db.sqlite3`, then run `migrate` and `seed_demo` again.
