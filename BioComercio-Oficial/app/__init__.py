import os

from flask import Flask
from flask_bcrypt import Bcrypt

bcrypt = Bcrypt()

from app.database import init_db
from app.routes import register_routes


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder=os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "templates"
        ),
        static_folder=os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "static"
        ),
        static_url_path="/static",
    )
    app.config["SECRET_KEY"] = os.environ.get(
        "BIOCOMERCIO_SECRET_KEY", "dev-cambiar-en-produccion-biocomercio-2026"
    )
    app.config["DATABASE"] = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "biocomercio.db"
    )

    bcrypt.init_app(app)

    with app.app_context():
        init_db(app)

    register_routes(app)
    return app
