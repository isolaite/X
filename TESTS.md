# Tests Guide

This repository contains tests for both backend (Python/pytest) and frontend (Vitest/Testing Library).

## Quick overview

- Backend tests: `backend/tests/` and `backend/test_*.py` files. Run with:
  - Activate virtualenv: `venv\Scripts\Activate.ps1` (PowerShell) or `venv\Scripts\activate` (CMD)
  - Run: `venv\Scripts\python.exe -m pytest -q`

- Frontend tests: `frontend/src/components/__tests__/` (component tests). Use Vitest (JS DOM).
  - From `frontend/` directory: `npm install` (first time) then `npm test` (or `pnpm`, `yarn` depending on your setup).

## Organization & labeling

- Backend tests live in `backend/tests/` (unit-style) and in `backend/` for integration/test scripts.
- Frontend component tests live close to components under `frontend/src/components/__tests__/`.
- Developer/debug scripts have been moved to `backend/dev_tools/` and **no longer** use `test_` filename prefix to avoid accidental pytest collection.

## Notes and best practices

- Put unit tests (fast, small) in `backend/tests/` and `frontend/src/components/__tests__/`.
- Integration or longer-running tests can go under `backend/integration_tests/` or `frontend/e2e/` as appropriate.

If you'd like, I can also add GitHub Actions workflows to run both backend and frontend tests in CI.
