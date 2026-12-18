from ninja import NinjaAPI
from ninja_jwt.controller import NinjaJWTDefaultController
from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()

api.register_controllers(NinjaJWTDefaultController)
from ninja import NinjaAPI
from ninja_jwt.authentication import JWTAuth
from stock.router import router as stock_router

api = NinjaAPI(title="EV ERP API", version="1.0.0")
api.add_router("/stock", stock_router, auth=JWTAuth())