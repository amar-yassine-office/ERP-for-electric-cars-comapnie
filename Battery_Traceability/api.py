from Battery_Traceability.router import router as battery_traceability_router

api.add_router("/battery-traceability", battery_traceability_router, auth=JWTAuth())