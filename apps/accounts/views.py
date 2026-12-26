from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.models import User, Group
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.views.decorators.cache import never_cache
from .models import UserProfile
import re
import random
import string
from django.contrib.auth import update_session_auth_hash

def is_admin(user):
    return user.is_superuser

@login_required
@user_passes_test(is_admin)
def user_create(request):
    groups = Group.objects.all()

    if request.method == 'POST':
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        department = request.POST.get('department')
        job_title = request.POST.get('job_title')
        employee_id = request.POST.get('employee_id') # ده هيكون الـ username
        password = request.POST.get('password')
        group_id = request.POST.get('group')

        # 1. التحقق من الكود الوظيفي (9 أرقام فقط)
        if not re.match(r'^\d{9}$', employee_id):
            messages.error(request, 'الكود الوظيفي يجب أن يكون 9 أرقام فقط!')
            return render(request, 'accounts/user_create.html', {'groups': groups})

        # 2. التحقق من كلمة المرور (8 أحرف على الأقل، حروف وأرقام)
        if len(password) < 8 or not re.search(r'[A-Za-z]', password) or not re.search(r'\d', password):
            messages.error(request, 'كلمة المرور يجب أن تكون 8 أحرف على الأقل وتحتوي على حروف وأرقام!')
            return render(request, 'accounts/user_create.html', {'groups': groups})

        # 3. التحقق من عدم تكرار المستخدم أو الكود
        if User.objects.filter(username=employee_id).exists():
            messages.error(request, 'هذا الكود الوظيفي مسجل بالفعل كمستخدم!')
        elif UserProfile.objects.filter(employee_id=employee_id).exists():
            messages.error(request, 'هذا الكود الوظيفي مسجل بالفعل!')
        else:
            try:
                # إنشاء المستخدم باستخدام الكود الوظيفي كـ Username
                user = User.objects.create_user(username=employee_id, password=password)
                user.first_name = first_name
                user.last_name = last_name
                user.save()

                # تحديث البروفايل
                user.profile.full_name = f"{first_name} {last_name}"
                user.profile.job_title = job_title
                user.profile.department = department
                user.profile.employee_id = employee_id
                user.profile.save()

                # إضافة الجروب (الصلاحية)
                if group_id:
                    group = Group.objects.get(id=group_id)
                    user.groups.add(group)
                    if group.name == 'مدراء النظام' or group.name == 'Managers':
                        user.is_staff = True
                        user.save()

                messages.success(request, f'تم إنشاء المستخدم {first_name} {last_name} بنجاح! يمكنه الدخول بالكود الوظيفي.')
                return redirect('dashboard')
            except Exception as e:
                messages.error(request, f'حدث خطأ: {e}')

    return render(request, 'accounts/user_create.html', {'groups': groups})


@never_cache
@login_required
@user_passes_test(is_admin)
def user_list(request):
    """عرض قائمة بكل المستخدمين"""
    users = User.objects.select_related('profile').all().order_by('-date_joined')
    return render(request, 'accounts/user_list.html', {'users': users})


# ==========================================
# دالة عرض الملف الشخصي
# ==========================================
@login_required
def profile(request):
    """عرض الملف الشخصي للمستخدم الحالي"""
    UserProfile.objects.get_or_create(user=request.user)
    return render(request, 'accounts/profile.html')


# ==========================================
# دالة تغيير كلمة المرور
# ==========================================
@login_required
def password_change(request):
    """تغيير كلمة المرور مع التحقق المخصص وإرسال الأخطاء للفورم"""
    context = {}
    
    if request.method == 'POST':
        old_password = request.POST.get('old_password')
        new_password1 = request.POST.get('new_password1')
        new_password2 = request.POST.get('new_password2')

        has_error = False

        if not request.user.check_password(old_password):
            context['error_old_password'] = 'كلمة المرور القديمة غير صحيحة!'
            has_error = True

        if len(new_password1) < 8 or not re.search(r'[A-Za-z]', new_password1) or not re.search(r'\d', new_password1):
            context['error_new_password'] = 'كلمة المرور الجديدة يجب أن تكون 8 أحرف على الأقل وتحتوي على حروف وأرقام!'
            has_error = True

        if new_password1 != new_password2:
            context['error_confirm_password'] = 'كلمة المرور الجديدة وتأكيدها غير متطابقين!'
            has_error = True

        if not has_error:
            request.user.set_password(new_password1)
            request.user.save()
            update_session_auth_hash(request, request.user)
            messages.success(request, 'تم تغيير كلمة المرور بنجاح!')
            return redirect('profile')

    return render(request, 'accounts/password_change.html', context)


# ==========================================
# دالة إعادة تعيين كلمة المرور (للأدمن)
# ==========================================
@login_required
@user_passes_test(is_admin)
def reset_password(request, user_id):
    """إعادة تعيين كلمة مرور المستخدم (للأدمن فقط)"""
    user_obj = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        new_password = request.POST.get('new_password')
        
        # التحقق من قوة الباسورد (8 أحرف على الأقل، حروف وأرقام)
        if len(new_password) < 8 or not re.search(r'[A-Za-z]', new_password) or not re.search(r'\d', new_password):
            messages.error(request, 'كلمة المرور يجب أن تكون 8 أحرف على الأقل وتحتوي على حروف وأرقام!')
            return render(request, 'accounts/reset_password_confirm.html', {'user_obj': user_obj})
            
        user_obj.set_password(new_password)
        user_obj.save()
        
        messages.success(request, f'تم تغيير كلمة المرور للمستخدم ({user_obj.username}) بنجاح!')
        return redirect('user_list')
        
    return render(request, 'accounts/reset_password_confirm.html', {'user_obj': user_obj})

from django.contrib.auth import authenticate, login
from django.views.decorators.csrf import csrf_protect

@csrf_protect
def custom_login(request):
    if request.user.is_authenticated:
        return redirect('dashboard') # لو مسجل دخول، وديه للداشبورد

    context = {}
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        
        # بنخزن القيم عشان ترجع للفورم لو فيه خطأ
        context['username_val'] = username
        
        # التحقق من 9 أرقام
        if not re.match(r'^\d{9}$', username):
            context['error_msg'] = 'كود المستخدم يجب أن يكون 9 أرقام فقط!'
            return render(request, 'accounts/login.html', context)

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('dashboard')
        else:
            context['error_msg'] = 'كود المستخدم أو كلمة المرور غير صحيحة.'
            
    return render(request, 'accounts/login.html', context)


