"""Dashboard for Canon for Enterprise: uvicorn canon.enterprise_server:app --port 8002"""
from mekokit.web.server import make_app

from .enterprise import build

app = make_app(build())
