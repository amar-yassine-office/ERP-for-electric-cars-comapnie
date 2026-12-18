from ninja_extra import NinjaExtraAPI
from ninja_jwt.controller import NinjaJWTDefaultController

from After_Sales_Service.router import router as after_sales_router
from Battery_Lifecycle.router import router as battery_lifecycle_router

api = NinjaExtraAPI(
    title="EV After-Sales & Operations API",
    version="1.0.0",
    description="REST API built with Django Ninja and django-ninja-jwt.",
)

api.register_controllers(NinjaJWTDefaultController)
api.add_router("/after-sales", after_sales_router)
api.add_router("/battery-lifecycle", battery_lifecycle_router)