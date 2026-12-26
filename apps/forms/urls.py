from django.urls import path
from . import views

urlpatterns = [
    path('', views.forms_menu, name='forms_menu'),
    
    # الحيازة
    path('possession/', views.possession_list, name='possession_list'), # قائمة
    path('possession/add/', views.possession_form, name='possession_form'),
    path('possession/print/<int:pk>/', views.possession_print, name='possession_print'),
    path('possession/delete/<int:pk>/', views.delete_possession, name='delete_possession'),
    path('possession/edit/<int:pk>/', views.edit_possession, name='edit_possession'),

    # طلب شراء
        # طلب شراء
    path('acquisition/', views.acquisition_list, name='acquisition_list'), # القائمة
    path('acquisition/add/', views.acquisition_request, name='acquisition_request'),
    path('acquisition/print/<int:pk>/', views.acquisition_print, name='acquisition_print'),
    path('acquisition/delete/<int:pk>/', views.acquisition_delete, name='acquisition_delete'),
    path('acquisition/edit/<int:pk>/', views.acquisition_edit, name='acquisition_edit'),
    
        # نقل حيازة
    path('transfer/', views.transfer_list, name='transfer_list'),
    path('transfer/add/', views.transfer_form, name='transfer_form'),
    path('transfer/print/<int:pk>/', views.transfer_print, name='transfer_print'),
    path('transfer/delete/<int:pk>/', views.transfer_delete, name='transfer_delete'),
    path('transfer/edit/<int:pk>/', views.transfer_edit, name='transfer_edit'),

    # استبعاد
    path('disposal/', views.disposal_list, name='disposal_list'),
    path('disposal/add/', views.disposal_form, name='disposal_form'),
    path('disposal/print/<int:pk>/', views.disposal_print, name='disposal_print'),
    path('disposal/delete/<int:pk>/', views.disposal_delete, name='disposal_delete'),
    path('disposal/edit/<int:pk>/', views.disposal_edit, name='disposal_edit'),
]