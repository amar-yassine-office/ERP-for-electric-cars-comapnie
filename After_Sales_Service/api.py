"""After-Sales Service API setup using Django Ninja and JWTAuth."""

from ninja_extra import NinjaExtraAPI
from ninja_jwt.controller import NinjaJWTDefaultController

from .router import router as after_sales_router

api = NinjaExtraAPI(
    title="EV After-Sales & Operations API",
    version="1.0.0",
    description="REST API built with Django Ninja and django-ninja-jwt.",
)

# JWT token obtain / refresh / verify endpoints
api.register_controllers(NinjaJWTDefaultController)

# Section 1 routes (protected via JWTAuth)
api.add_router("/after-sales", after_sales_router)