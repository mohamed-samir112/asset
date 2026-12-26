from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # path('login/', auth_views.LoginView.as_view(template_name='accounts/login.html'), name='login'),
    path('login/', views.custom_login, name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    
    # دول بتوع إدارة المستخدمين
    path('users/', views.user_list, name='user_list'),       # <--- ده اللي ناقص
    path('users/create/', views.user_create, name='user_create'),
    path('profile/', views.profile, name='profile'),
    path('password-change/', views.password_change, name='password_change'),
    path('users/<int:user_id>/reset-password/', views.reset_password, name='reset_password'),
    
]