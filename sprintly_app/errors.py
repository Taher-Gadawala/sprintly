"""Friendly error pages (FS2101-359).

People see a short, plain page. They never see a stack trace, a file path or SQL. The 500
page shows a short reference; the same reference is written next to the full traceback in
the log file, so an admin can find exactly what happened.
"""
import logging
import uuid

from flask import render_template, request, session
from werkzeug.exceptions import BadRequest, HTTPException

LOGGER_NAME = "sprintly"

COPY = {
    400: ("That did not work", "The page may have been open for too long. Go back, reload it and try again."),
    403: ("You do not have access to this page", "Your account is not allowed to see this. If you think that is a mistake, ask your admin or manager."),
    404: ("We cannot find that page", "The link may be old, or the page was deleted."),
    405: ("That action is not available", "Go back and use the buttons on the page instead."),
    429: ("Too many attempts", "Please wait a little while and try again."),
    500: ("Something went wrong on our side", "We have recorded what happened. Please try again in a moment."),
}


def _who():
    return session.get("user_id", "anonymous")


def register(app):
    logger = logging.getLogger(LOGGER_NAME)

    def page(code, detail=None, reference=None):
        title, message = COPY.get(code, ("Something went wrong", "Please go back and try again."))
        return render_template("error.html", code=code, title=title, message=detail or message,
                               reference=reference), code

    @app.errorhandler(HTTPException)
    def http_error(err):
        code = err.code or 500
        if code >= 500:
            return server_error(err)
        logger.info("%s %s %s user=%s %s", code, request.method, request.path, _who(), "denied" if code == 403 else "")
        detail = err.description if code == 400 and err.description != BadRequest.description else None
        return page(code, detail)

    @app.errorhandler(Exception)
    def server_error(err):
        reference = uuid.uuid4().hex[:8].upper()
        logger.error("500 ref=%s %s %s user=%s", reference, request.method, request.path, _who(), exc_info=err)
        return page(500, reference=reference)
