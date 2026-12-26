from django.contrib import admin
from .models import MainAsset, Category, CategoryType, AssetMovement


@admin.register(MainAsset)
class MainAssetAdmin(admin.ModelAdmin):
    list_display = ('code', 'name_ar', 'name_en')
    search_fields = ('code', 'name_ar', 'name_en')


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('code', 'name_ar', 'main_asset')
    list_filter = ('main_asset',)
    search_fields = ('code', 'name_ar', 'name_en')
    readonly_fields = ('code',)


@admin.register(CategoryType)
class CategoryTypeAdmin(admin.ModelAdmin):
    list_display = (
        'full_code', 'name_ar', 'category',
        'branch', 'floor', 'efficiency'
    )
    list_filter = (
        'branch', 'category', 'floor',
        'efficiency', 'condition_type'
    )
    search_fields = ('full_code', 'name_ar', 'name_en')
    readonly_fields = ('full_code', 'qr_code', 'created_at', 'updated_at')

@admin.register(AssetMovement)
class AssetMovementAdmin(admin.ModelAdmin):
    list_display = (
        'category_type', 'movement_type',
        'from_branch', 'to_branch', 'movement_date'
    )
    list_filter = ('movement_type', 'from_branch', 'to_branch')
    search_fields = ('category_type__full_code', 'category_type__name_ar', 'notes')
    readonly_fields = ('movement_date',)