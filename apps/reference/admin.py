from django.contrib import admin
from .models import (
    BusinessLine, Branch, Location,
    Floor, SectorGroup, SectorItem
)


@admin.register(BusinessLine)
class BusinessLineAdmin(admin.ModelAdmin):
    list_display = ('code', 'name')
    search_fields = ('code', 'name')


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('code', 'name')


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'parent', 'branch')
    list_filter = ('branch',)
    search_fields = ('code', 'name')


@admin.register(Floor)
class FloorAdmin(admin.ModelAdmin):
    list_display = ('code', 'name')
    search_fields = ('code', 'name')


@admin.register(SectorGroup)
class SectorGroupAdmin(admin.ModelAdmin):
    list_display = ('code', 'name')
    search_fields = ('code', 'name')


@admin.register(SectorItem)
class SectorItemAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'group')
    list_filter = ('group',)
    search_fields = ('code', 'name')

# Register your models here.
