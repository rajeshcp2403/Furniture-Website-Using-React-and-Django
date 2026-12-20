# Furniture Store API

Django REST Framework API for a furniture store. It includes authentication, catalog management, shopping carts, checkout, orders, and payment processing.

## Features

- JWT authentication and user registration
- Email OTP verification for registration and login
- Categories, subcategories, products, images, and product variants
- Authenticated shopping carts
- Product and variant stock validation
- Checkout with order snapshots
- Order status management and cancellation
- Payment initiation, completion, failure, and refunds
- Automatic stock restoration for cancelled or fully refunded orders
- Django admin integration

## Tech Stack

- Python
- Django
- Django REST Framework
- Simple JWT
- PostgreSQL
- Pillow

## Project Structure

- `accounts/` - custom user model and authentication
- `catalog/` - categories, products, variants, and images
- `cart/` - shopping cart and cart items
- `orders/` - orders, order items, checkout, and cancellation
- `payments/` - payment records and payment lifecycle
- `config/` - Django project settings and root routes

## Setup

### 1. Create an environment

```powershell
python -m venv env
.\env\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure PostgreSQL

Create a PostgreSQL database named `furniture_db`, then update `config/settings.py` if your local database credentials differ.

### 3. Apply migrations

```powershell
python manage.py migrate
```

### 4. Create an administrator

```powershell
python manage.py createsuperuser
```

### 5. Run the server

```powershell
python manage.py runserver
```

The API is available at `http://127.0.0.1:8000/`, and Django admin is available at `http://127.0.0.1:8000/admin/`.

## React Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173/`. Copy `frontend/.env.example` to `frontend/.env` if the API is hosted somewhere other than `http://127.0.0.1:8000`.

## Gemini Furniture Assistant

Set `GEMINI_API_KEY` in the root `.env` file before using the AI assistant:

```text
GEMINI_API_KEY=your-real-gemini-api-key
GEMINI_MODEL=gemini-2.0-flash
```

Restart Django after changing `.env`. The assistant supports furniture-text questions, image uploads, and PDF/TXT document uploads. It rejects unrelated topics and uses Django catalog data for grounded product answers.

## SMTP and Registration OTP

Configure real email delivery in the root `.env` file:

```text
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
EMAIL_USE_TLS=true
EMAIL_USE_SSL=false
DEFAULT_FROM_EMAIL=your-email@gmail.com
```

For Gmail, use a Google App Password rather than the normal account password. Restart Django after updating SMTP settings.

## API Routes

- `api/auth/register/` - register
- `api/auth/login/` - validate credentials and send a login OTP
- `api/auth/login/verify/` - verify an OTP and obtain JWT tokens
- `api/auth/login/resend/` - resend a registration or login OTP
- `api/auth/refresh/` - refresh an access token
- `api/cart/` - retrieve the current user's cart
- `api/cart/cart-items/` - add, update, or remove cart items
- `api/orders/` - list or create orders
- `api/orders/checkout/` - create an order from the cart
- `api/orders/<id>/cancel/` - cancel an order
- `api/orders/<id>/status/` - update an order status as staff
- `api/payments/` - list payment records
- `api/payments/initiate/` - initiate an order payment
- `api/payments/<id>/complete/` - complete a payment as staff
- `api/payments/<id>/fail/` - fail a payment as staff
- `api/payments/<id>/refund/` - refund a payment as staff

## Testing

Run all project tests:

```powershell
python manage.py test
```

Run focused app tests:

```powershell
python manage.py test accounts cart catalog orders payments
```
