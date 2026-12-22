# Contributing to TransformerGuard AI

Thank you for your interest in contributing to **TransformerGuard AI**!

## Development Workflow

1. Fork the repository and create a feature branch:
   ```bash
   git checkout -b feat/your-feature-name
   ```
2. Keep secrets, `.env` files, private dataset URLs, SMTP credentials, and database files out of commits.
3. Follow the existing modular structure (`backend/` for FastAPI + ML services, `frontend/` for React + TypeScript).
4. Run the automated verification checks before opening a Pull Request:
   ```bash
   python -m pytest backend/tests/test_api.py -v
   cd frontend && npm run build
   ```
5. Open a Pull Request describing your changes, test results, and any new environment variables added to `.env.example`.
