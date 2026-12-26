from django.db import models
from django.contrib.auth.models import User, Group, Permission
from django.db.models.signals import post_save, post_migrate
from django.dispatch import receiver

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile', verbose_name='المستخدم')
    full_name = models.CharField(max_length=255, verbose_name='الاسم بالكامل')
    job_title = models.CharField(max_length=255, verbose_name='الوظيفة')
    department = models.CharField(max_length=255, verbose_name='الإدارة')
    employee_id = models.CharField(max_length=50, unique=True, verbose_name='الكود الوظيفي / ID')

    class Meta:
        verbose_name = 'ملف مستخدم'
        verbose_name_plural = 'ملفات المستخدمين'

    def __str__(self):
        return f"{self.full_name} - {self.job_title}"

# 1. الكود ده بيخلي أي مستخدم جديد يتعمل له بروفايل أوتوماتيك
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)

# 2. الكود ده بيعمل الجروبات (الصلاحيات) أوتوماتيك أول ما تعمل migrate
def create_default_groups(sender, **kwargs):
    # جروب المشاهدين (View Only)
    viewers_group, created = Group.objects.get_or_create(name='مشاهدين')
    if created:
        permissions = Permission.objects.filter(
            codename__startswith='view_',
            content_type__app_label__in=['assets', 'reference']
        )
        viewers_group.permissions.set(permissions)

    # جروب مدخلي البيانات (Add & Change & View)
    data_entry_group, created = Group.objects.get_or_create(name='مدخلي بيانات')
    if created:
        permissions = Permission.objects.filter(
            codename__regex=r'^(view|add|change)_',
            content_type__app_label__in=['assets', 'reference']
        )
        data_entry_group.permissions.set(permissions)

    # جروب مدراء النظام (كل حاجة)
    managers_group, created = Group.objects.get_or_create(name='مدراء النظام')
    if created:
        permissions = Permission.objects.filter(
            content_type__app_label__in=['assets', 'reference']
        )
        managers_group.permissions.set(permissions)

post_migrate.connect(create_default_groups)