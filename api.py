from django.core.exceptions import ObjectDoesNotExist, ValidationError
from ninja_extra import NinjaExtraAPI
from ninja_jwt.authentication import JWTAuth
from ninja_jwt.controller import NinjaJWTDefaultController
from stock.router import router as stock_router

api = NinjaExtraAPI(title="EV ERP API", version="1.0.0")

# Registers /api/token/pair, /api/token/refresh, /api/token/verify
api.register_controllers(NinjaJWTDefaultController)

# Registers all /api/stock/... endpoints
api.add_router("/stock", stock_router, auth=JWTAuth())


@api.exception_handler(ValidationError)
def on_validation_error(request, exc: ValidationError):
    return api.create_response(
        request,
        {"detail": exc.messages if hasattr(exc, "messages") else str(exc)},
        status=400,
    )


@api.exception_handler(ObjectDoesNotExist)
def on_not_found(request, exc: ObjectDoesNotExist):
    return api.create_response(request, {"detail": str(exc)}, status=404)