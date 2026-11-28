from fastapi import FastAPI

from app.api import (
    admin,
    admin_attendance,
    attendance,
    auth,
    competitions,
    dashboard_stats,
    groups,
    personal_bests,
    results,
    swimmers,
    utils,
    yarmill,
)

_routers = [
    auth,
    admin,
    admin_attendance,
    attendance,
    competitions,
    groups,
    personal_bests,
    swimmers,
    results,
    dashboard_stats,
    utils,
    yarmill,
]


def register_routers(app: FastAPI):
    for module in _routers:
        app.include_router(module.router, prefix="/api")
