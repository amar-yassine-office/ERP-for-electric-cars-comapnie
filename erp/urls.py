"""
URL configuration for erp project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from ninja import NinjaAPI

api = NinjaAPI()
from ninja_jwt.authentication import JWTAuth
from Vehicle_Software_and_OTA_Updates.router import router as ota_router

api.add_router("/vehicle-software-ota/", ota_router, auth=JWTAuth())
from After_Sales_Service.router import router as after_sales_router
api.add_router("/after-sales", after_sales_router)
from Battery_Lifecycle_Management.router import router as battery_lifecycle_router

api.add_router("/battery-lifecycle", battery_lifecycle_router, auth=JWTAuth())
from Battery_Traceability.router import router as battery_traceability_router

api.add_router("/battery-traceability/", battery_traceability_router, auth=JWTAuth())




urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', api.urls),
]
