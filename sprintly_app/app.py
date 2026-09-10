import os
from flask import Flask

import database as db
from auth import current_user, sidebar_nav
from blueprints import auth_routes, groups, boards, tasks, team
from blueprints import main_stub as main   # temporary stub 


def create_app():
    app = Flask(__name__)
    app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me-before-deploying")

    for module in (auth_routes, main, groups, boards, tasks, team):
        app.register_blueprint(module.bp)

    @app.context_processor
    def inject_globals():
        user = current_user()
        return dict(current_user=user, nav=sidebar_nav(user) if user else [])

    return app


app = create_app()

if __name__ == "__main__":
    if not os.path.exists(db.DB_PATH):
        db.init_db()
        print("Database created at", db.DB_PATH)
    app.run(debug=True, host="0.0.0.0", port=5001)
