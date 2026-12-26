from django.urls import path
from . import views

urlpatterns = [
    path('', views.reports_menu, name='reports_menu'),
    path('asset-register/', views.report_asset_register, name='report_asset_register'),
    path('export/asset-register/', views.export_report_asset_register, name='export_report_asset_register'),
    path('depreciation/', views.report_depreciation, name='report_depreciation'),
    
    
    # السطر الجديد اللي هيحل المشكلة
    path('export/depreciation/', views.export_report_depreciation, name='export_report_depreciation'),
    
    path('additions/', views.report_additions, name='report_additions'),
    path('disposals/', views.report_disposals, name='report_disposals'),
    path('location-details/', views.report_location_details, name='report_location_details'),
    path('type-locations/', views.report_type_locations, name='report_type_locations'),
    path('export/additions/', views.export_report_additions, name='export_report_additions'),
    path('export/disposals/', views.export_report_disposals, name='export_report_disposals'),
    path('fully-depreciated/', views.report_fully_depreciated, name='report_fully_depreciated'),
    path('export/fully-depreciated/', views.export_report_fully_depreciated, name='export_report_fully_depreciated'),
    path('location-details/', views.report_location_details, name='report_location_details'),
    path('export/location-details/', views.export_report_location_details, name='export_report_location_details'),
    path('type-locations/', views.report_type_locations, name='report_type_locations'),
    path('export/type-locations/', views.export_report_type_locations, name='export_report_type_locations'),

# ==========السيارات=============#
    path('vehicles/', views.report_vehicles_register, name='report_vehicles_register'),
    path('export/vehicles/', views.export_report_vehicles_register, name='export_report_vehicles_register'),
    path('vehicles-depreciation/', views.report_vehicles_depreciation, name='report_vehicles_depreciation'),
    path('export/vehicles-depreciation/', views.export_report_vehicles_depreciation, name='export_report_vehicles_depreciation'),
]