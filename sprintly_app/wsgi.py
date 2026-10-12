"""Entry point for the production server.

    gunicorn wsgi:app                  (Render, Railway, a VPS, Docker)
    from wsgi import application       (PythonAnywhere: paste into its WSGI file)

Set SPRINTLY_ENV=production, SECRET_KEY and SPRINTLY_DB in the host's environment first
(see docs/DEPLOYMENT.md). Nothing here starts a development server.
"""
from app import create_app

app = create_app()
application = app          # the name PythonAnywhere looks for
