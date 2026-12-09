# Monorepo

- `services/` holds the backend services. Each one is its own Lambda with a `handler.py`.
- `bff/admin/` is the admin portal's backend-for-frontend. It routes the portal's calls to the services.
- `apps/price-calculator/` is an app that keeps its own Lambda beside it, in `apps/price-calculator/lambda/`.
- `docs/` holds the specs.

Run the tests with `python3 -m unittest discover tests`.
