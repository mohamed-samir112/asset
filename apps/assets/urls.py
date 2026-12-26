from django.urls import path
from . import views

urlpatterns = [
    # الصفحة الرئيسية
    path('branches/', views.home, name='home'),
    path('', views.dashboard, name='dashboard'),    # الفرع (صفحة أنواع الأصول )
    path('branch/<str:branch_code>/', views.branch_detail, name='branch_detail'),

    #  أنواع الأصول
    path('category-type/new/', views.category_type_new, name='category_type_new'),
    path('category-type/<int:pk>/', views.category_type_detail, name='category_type_detail'),
    path('category-type/<int:pk>/edit/', views.category_type_edit, name='category_type_edit'),
    path('category-type/<int:pk>/delete/', views.category_type_delete, name='category_type_delete'),

    # الفئات
    path('category/new/', views.category_new, name='category_new'),
    path('category/<int:pk>/edit/', views.category_edit, name='category_edit'),
    path('category/<int:pk>/delete/', views.category_delete, name='category_delete'),

    #فئات الأصول 
    path('main-assets/', views.main_assets_list, name='main_assets_list'),
    path('main-asset/new/', views.main_asset_new, name='main_asset_new'),
    path('main-asset/<str:code>/edit/', views.main_asset_edit, name='main_asset_edit'),
    path('main-asset/<str:code>/delete/', views.main_asset_delete, name='main_asset_delete'),

    # السيارات
    path('vehicles/', views.vehicles_list, name='vehicles_list'),
    path('vehicles/new/', views.vehicle_new, name='vehicle_new'),
    path('vehicles/<int:pk>/', views.vehicle_detail, name='vehicle_detail'),
    path('vehicles/<int:pk>/edit/', views.vehicle_edit, name='vehicle_edit'),
    path('vehicles/<int:pk>/delete/', views.vehicle_delete, name='vehicle_delete'),
    path('vehicles/<int:pk>/movement/add/', views.vehicle_movement_add, name='vehicle_movement_add'),

    # APIs
    path('api/locations/', views.api_locations, name='api_locations'),
    path('api/categories/', views.api_categories, name='api_categories'),
    path('api/sectors/', views.api_sectors, name='api_sectors'),


        # الحركات
    path('movements/', views.movements_list, name='movements_list'),
    path('category-type/<int:ct_id>/movement/add/', views.movement_add, name='movement_add'),
        # الداشبورد
    path('dashboard/', views.dashboard, name='dashboard'),
    path('branch/<str:branch_code>/financial/', views.branch_financial_detail, name='branch_financial_detail'),

    path('import/<str:type>/', views.import_excel, name='import_excel'),
    path('download-template/<str:type>/', views.download_template, name='download_template'),
    path('add-menu/<str:type>/', views.add_menu, name='add_menu'),




    path('export/assets/', views.export_types_excel, name='export_types_excel'),
    path('export/vehicles/', views.export_vehicles_excel, name='export_vehicles_excel'),
    path('export/movements/', views.export_movements_excel, name='export_movements_excel'),
    path('excluded-assets/', views.excluded_assets_list, name='excluded_assets_list'),


    # الجرد
    path('inventory/', views.inventory_list, name='inventory_list'),
    path('inventory/new/', views.inventory_create, name='inventory_create'),
    path('inventory/<int:session_id>/', views.inventory_detail, name='inventory_detail'),
    path('inventory/<int:session_id>/scan/', views.inventory_scan, name='inventory_scan'),
    path('inventory/<int:session_id>/close/', views.inventory_close, name='inventory_close'),
    path('inventory/<int:session_id>/export/', views.export_inventory_excel, name='export_inventory_excel'),
    path('qr-labels/print/', views.qr_print_labels, name='qr_print_labels'),



    path('backup/', views.backup_database, name='backup_database'),

]