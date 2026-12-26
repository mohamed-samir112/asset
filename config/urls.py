"""
URL configuration for config project.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView

urlpatterns = [
    path('my-secret-admin/', admin.site.urls),

     # 2. أول ما تفتح الموقع (الرابط الرئيسي)، هيحولك على طول لصفحة تسجيل الدخول
    path('', RedirectView.as_view(url='/accounts/login/', permanent=True), name='home_redirect'),
    
    # 1. مسارات الحسابات (تسجيل الدخول والخروج وإدارة المستخدمين)
    path('accounts/', include('apps.accounts.urls')), 

   
    # 3. مسارات التطبيق (عشان صفحة الفروع والأصول وغيرها)
    path('', include('apps.assets.urls')),
    
    # 4. مسارات التقارير
    path('reports/', include('apps.reports.urls')),


    path('forms/', include('apps.forms.urls')),

]

# خدمة ملفات الميديا (الصور) في وضع التطوير
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)