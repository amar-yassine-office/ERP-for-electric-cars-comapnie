"""Central Django Ninja API instance with JWT authentication and OTA router."""

from ninja import NinjaAPI
from ninja_jwt.authentication import JWTAuth

from .router import router as ota_router

api = NinjaAPI(
    title="EV ERP Backend API",
    version="1.0.0",
    auth=JWTAuth(),
)

api.add_router("/vehicle-software-ota/", ota_router, auth=JWTAuth())