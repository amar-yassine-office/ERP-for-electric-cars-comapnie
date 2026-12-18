from django.core.exceptions import ObjectDoesNotExist, ValidationError
from ninja import NinjaAPI
from ninja_jwt.authentication import JWTAuth
from ninja_jwt.controller import NinjaJWTDefaultController
from ninja_extra import NinjaExtraAPI
from .router import router as stock_router

# Option A: Project-level NinjaExtraAPI with JWT token endpoints (/api/token/pair, /api/token/refresh)
api = NinjaExtraAPI(title="EV ERP API", version="1.0.0")
api.register_controllers(NinjaJWTDefaultController)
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