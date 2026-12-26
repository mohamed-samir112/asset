from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Q
from apps.reference.models import (
    Branch, Location, Floor, SectorItem, BusinessLine
)
from .models import MainAsset, Category, CategoryType, AssetMovement
from django.http import JsonResponse
from .models import MainAsset, Category, CategoryType, AssetMovement, Vehicle

from apps.reference.models import (
    Branch, Location, Floor, SectorItem, BusinessLine, SectorGroup
)
from apps.reference.models import Branch
from apps.assets.models import MainAsset, Category, CategoryType
from django.db.models import Sum, Count
from .models import AssetMovement
from django.conf import settings
import os
from apps.reference.models import Branch
from django.core.paginator import Paginator
import openpyxl
from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.contrib.auth.decorators import login_required, permission_required

# ============================================================
# 1) الصفحة الرئيسية - الفروع
# ============================================================

RETURN_MAINTENANCE_EFFICIENCY_CHOICES = [
    ('working', 'يعمل بكفاءة'),
    ('working_50', 'كفاءة 50%'),
    ('not_working_after_repair', 'لا يعمل بعد الإصلاح'),
    ('damaged', 'تالف'),
]

@login_required
@never_cache
def home(request):

    selected_branch = request.GET.get('branch', '')
    category_filter = request.GET.get('category', '')
    efficiency_filter = request.GET.get('efficiency', '')
    search_query = request.GET.get('q', '')

    # كل الفروع
    branches = Branch.objects.exclude(code='00').order_by('code')

    # أنواع الأصول
    types = CategoryType.objects.select_related(
        'branch', 'category', 'category__main_asset',
        'location', 'floor', 'sector'
    )

    # الفلترة بالفرع
    selected_branch_obj = None
    if selected_branch:
        types = types.filter(branch_id=selected_branch)
        selected_branch_obj = Branch.objects.filter(code=selected_branch).first()

    # الفلترة بالمجموعة
    if category_filter:
        types = types.filter(category_id=category_filter)

    # الفلترة بالحالة
    if efficiency_filter:
        types = types.filter(efficiency=efficiency_filter)

    # البحث
    if search_query:
        types = types.filter(
            Q(name_ar__icontains=search_query) |
            Q(name_en__icontains=search_query) |
            Q(full_code__icontains=search_query)|
            Q(room_number__icontains=search_query)|
            Q(model__icontains=search_query) |         # البحث بالموديل
            Q(serial_number__icontains=search_query) |  # البحث بالسيريال
            Q(purchase_form_no__icontains=search_query) |
            Q(possession_form_no__icontains=search_query) |
            Q(transfer_form_no__icontains=search_query) |
            Q(disposal_form_no__icontains=search_query)
        )

    types = types.order_by('-created_at')

    # ===== إعداد الترقيم (Pagination) =====
    paginator = Paginator(types, 20) # 20 أصل في كل صفحة
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # المجموعات المتاحة (للفلتر)
    if selected_branch:
        category_ids = CategoryType.objects.filter(branch_id=selected_branch).values_list('category_id', flat=True).distinct()
    else:
        category_ids = CategoryType.objects.values_list('category_id', flat=True).distinct()

    categories = Category.objects.filter(id__in=category_ids).select_related('main_asset').order_by('main_asset__code', 'code')

    context = {
        'branches': branches,
        'page_obj': page_obj, # <--- غيرنا types لـ page_obj
        'categories': categories,
        'selected_branch': selected_branch,
        'selected_branch_obj': selected_branch_obj,
        'category_filter': category_filter,
        'efficiency_filter': efficiency_filter,
        'search_query': search_query,
        'efficiency_choices': CategoryType.EFFICIENCY_CHOICES,
    }
    return render(request, 'home.html', context) # ← home.html مش branch_detail.html
# ============================================================
# 2) صفحة الفرع - كل  أنواع الأصول + فلاتر
# ============================================================


@login_required
def branch_detail(request, branch_code):
    branch = get_object_or_404(Branch, code=branch_code)

    # الفلاتر
    category_filter = request.GET.get('category', '')
    efficiency_filter = request.GET.get('efficiency', '')
    search_query = request.GET.get('q', '')

    types = CategoryType.objects.filter(branch=branch).select_related(
        'location', 'floor', 'sector', 'category', 'category__main_asset'
    )

    if category_filter:
        types = types.filter(category_id=category_filter)
    if efficiency_filter:
        types = types.filter(efficiency=efficiency_filter)
    if search_query:
        types = types.filter(
            Q(name_ar__icontains=search_query) |
            Q(name_en__icontains=search_query) |
            Q(full_code__icontains=search_query) |
            Q(model__icontains=search_query) |         # <--- البحث بالموديل
            Q(serial_number__icontains=search_query)   # <--- البحث بالسيريال
        )

    types = types.order_by('-created_at')

    # الفئات المستخدمة في الفرع ده (للفلتر)
    category_ids = (
        CategoryType.objects
        .filter(branch=branch)
        .values_list('category_id', flat=True)
        .distinct()
    )
    categories = Category.objects.filter(
        id__in=category_ids
    ).select_related('main_asset')

    context = {
        'branch': branch,
        'types': types,
        'categories': categories,
        'category_filter': category_filter,
        'efficiency_filter': efficiency_filter,
        'search_query': search_query,
        'efficiency_choices': CategoryType.EFFICIENCY_CHOICES,
    }
    return render(request, 'branch_detail.html', context)


# ============================================================
# 3) تفاصيل نوع أصل
# ============================================================

@login_required
def category_type_detail(request, pk):
    ct = get_object_or_404(CategoryType, pk=pk)
    
    # جلب كل الحركات مرتبة من الأحدث للأقدم
    movements = ct.movements.select_related(
        'category_type', 'category_type__sector', 'category_type__floor',
        'from_branch', 'from_location', 
        'to_branch', 'to_location', 'to_sector', 'to_floor'
    ).order_by('-movement_date')
    
    # جلب آخر حركة (عشان نعرض منها وإليها)
    last_movement = movements.first()

    return render(request, 'category_type_detail.html', {
        'ct': ct,
        'movements': movements,
        'last_movement': last_movement,
    })

# ============================================================
# 4) إضافة / تعديل نوع أصل
# ============================================================


@login_required
@permission_required('assets.add_categorytype', raise_exception=True)
def category_type_new(request):
    return _category_type_form(request, pk=None)

@login_required
@permission_required('assets.change_categorytype', raise_exception=True)
def category_type_edit(request, pk):
    return _category_type_form(request, pk=pk)


def _category_type_form(request, pk=None):
    ct = None
    if pk:
        ct = get_object_or_404(CategoryType, pk=pk)

    # متغير عشان نعرف لو فيه خطأ
    has_error = False

    if request.method == 'POST':
        try:
            is_new = False
            if ct is None:
                ct = CategoryType()
                is_new = True

            ct.business_line_id = request.POST.get('business_line')
            ct.branch_id = request.POST.get('branch')
            ct.location_id = request.POST.get('location')
            ct.sector_id = request.POST.get('sector')
            ct.floor_id = request.POST.get('floor')
            ct.category_id = request.POST.get('category')
            ct.name_ar = request.POST.get('name_ar')
            ct.name_en = request.POST.get('name_en', '')
            ct.model = request.POST.get('model', '')
            serial_number = request.POST.get('serial_number', '').strip()
            
            # التحقق من السيريال لو موجود
            if serial_number:
                # التأكد إن السيريال مش متسجل في أصل تاني (لو بنعدل، نتجاهل نفسه)
                existing_serial = CategoryType.objects.filter(serial_number=serial_number)
                if pk:
                    existing_serial = existing_serial.exclude(pk=pk)
                
                if existing_serial.exists():
                    messages.error(request, 'هذا السيريال مسجل بالفعل لأصل آخر!')
                    has_error = True # لوقف الحفظ
                else:
                    ct.serial_number = serial_number
            else:
                ct.serial_number = None
            ct.efficiency = request.POST.get('efficiency', 'working')
            ct.condition_type = request.POST.get('condition_type', 'new')
            ct.price = request.POST.get('price') or None
            ct.purchase_date = request.POST.get('purchase_date') or None
            ct.warranty_years = int(request.POST.get('warranty_years', 0) or 0)
            ct.notes = request.POST.get('notes', '')
            ct.room_number = request.POST.get('room_number')
            ct.purchase_form_no = request.POST.get('purchase_form_no')
            ct.possession_form_no = request.POST.get('possession_form_no')
            ct.transfer_form_no = request.POST.get('transfer_form_no')
            ct.disposal_form_no = request.POST.get('disposal_form_no')
            if not pk: 
                ct.created_by = request.user
            ct.save()
            
            messages.success(
                request,
                f'تم {"تعديل" if pk else "إضافة"} نوع الأصل : {ct.full_code}'
            )
            return redirect('category_type_detail', pk=ct.id)
            
        except Exception as e:
            messages.error(request, f'خطأ: يرجى التأكد من البيانات المدخلة. ({e})')
            has_error = True # بنرفع العلم إن فيه خطأ

    # --- الجزء الخاص بجلب البيانات للـ GET ---
    # لو فيه خطأ، بناخد القيم من الـ POST عشان الفورم ميفضاش
    # لو مفيش خطأ، بناخد القيم من الداتابيز (في حالة التعديل) أو فاضية (في حالة الإضافة)
    
    if request.method == 'POST' and has_error:
        # قيم الفورم اللي إنت كتبتها
        form_data = request.POST
        selected_branch = request.POST.get('branch', '')
        selected_category = request.POST.get('category', '')
    else:
        # القيم العادية
        form_data = None
        selected_branch = request.GET.get('branch', ct.branch_id if ct else '')
        selected_category = request.GET.get('category', ct.category_id if ct else '')

    # جلب الفرع
    selected_branch_obj = None
    if selected_branch:
        selected_branch_obj = Branch.objects.filter(code=selected_branch).first()
        
    # جلب المواقع
    if selected_branch:
        if selected_branch in ['01', '02']:
            locations = Location.objects.filter(
                Q(branch_id=selected_branch) | Q(branch_id='00')
            ).order_by('code')
        else:
            locations = Location.objects.filter(
                branch_id=selected_branch
            ).order_by('code')
    else:
        locations = Location.objects.all().order_by('code')

    context = {
        'ct': ct,
        'form_data': form_data, # بنبعت بيانات الفورم للـ HTML
        'business_lines': BusinessLine.objects.all(),
        'branches': Branch.objects.exclude(code='00').order_by('code'),
        'locations': locations,
        'sector_groups': SectorGroup.objects.all().order_by('code'),
        'sectors': SectorItem.objects.all().order_by('code'),
        'floors': Floor.objects.all().order_by('code'),
        'main_assets': MainAsset.objects.exclude(code='005').order_by('code'),
        'categories': Category.objects.all().select_related('main_asset'),
        'selected_branch': selected_branch,
        'selected_branch_obj': selected_branch_obj,
        'selected_category': selected_category,
        'efficiency_choices': CategoryType.EFFICIENCY_CHOICES,
        'condition_choices': CategoryType.CONDITION_CHOICES,
    }
    return render(request, 'category_type_form.html', context)

# 5) حذف نوع أصل
# ============================================================


@login_required
@permission_required('assets.delete_categorytype', raise_exception=True)
def category_type_delete(request, pk):
    ct = get_object_or_404(CategoryType, pk=pk)
    next_url = request.GET.get('next', '') or request.POST.get('next', '')

    if request.method == 'POST':
        branch_code = ct.branch.code
        full_code = ct.full_code
        ct.delete()
        messages.success(request, f'تم حذف نوع الأصل "{full_code}" بنجاح')
        
        if next_url:
            return redirect(next_url)
        return redirect('branch_detail', branch_code=branch_code)

    # عرض صفحة التأكيد
    return render(request, 'category_type_delete_confirm.html', {
        'ct': ct,
        'next_url': next_url,
    })
# ============================================================
# 6) إضافة / تعديل فئة
# ============================================================


@login_required
@permission_required('assets.add_category', raise_exception=True)
def category_new(request):
    return _category_form(request, pk=None)

@login_required
@permission_required('assets.change_category', raise_exception=True)
def category_edit(request, pk):
    return _category_form(request, pk=pk)


def _category_form(request, pk=None):
    cat = None
    if pk:
        cat = get_object_or_404(Category, pk=pk)

    if request.method == 'POST':
        try:
            if cat is None:
                cat = Category()
            cat.main_asset_id = request.POST['main_asset']
            cat.name_ar = request.POST['name_ar']
            # تم مسح السطر الخاص بالاسم الإنجليزي
            cat.save()
            messages.success(
                request,
                f'تم {"تعديل" if pk else "إضافة"} نوع الأصل: {cat.full_code}'
            )
            return redirect('main_assets_list')
        except Exception as e:
            messages.error(request, f'خطأ: {e}')

    selected_main_asset = request.GET.get('main_asset', '')

    return render(request, 'category_form.html', {
        'cat': cat,
        'main_assets': MainAsset.objects.all().order_by('code'),
        'selected_main_asset': selected_main_asset,
    })
# ============================================================
# 7) حذف فئة
# ============================================================



@login_required
@permission_required('assets.delete_category', raise_exception=True)
def category_delete(request, pk):
    cat = get_object_or_404(Category, pk=pk)
    types = cat.types.all()
    types_count = types.count()

    # ← الصفحة اللي هنرجع لها بعد الحذف
    next_url = request.GET.get('next', '') or request.POST.get('next', '')

    if request.method == 'POST':
        try:
            cat.delete()
            messages.success(
                request,
                f'تم حذف مجموعة أصول "{cat.name_ar}" و {types_count} نوع أصل مربوطة بها.'
            )
        except Exception as e:
            messages.error(request, f'خطأ: {e}')

        # ارجع للصفحة اللي جاي منها
        if next_url:
            return redirect(next_url)
        return redirect('main_assets_list')

    # GET: عرض صفحة التأكيد
    return render(request, 'category_delete_confirm.html', {
        'cat': cat,
        'types': types,
        'types_count': types_count,
        'next_url': next_url,
    })

# ============================================================
# 8) قائمة فئات الأصول + الفئات
# ============================================================
@login_required
def main_assets_list(request):
    main_assets = MainAsset.objects.prefetch_related('categories').all()
    return render(request, 'main_assets_list.html', {
        'main_assets': main_assets,
    })


# ============================================================
# 9) إضافة / تعديل  فئة أصول
# ============================================================
@login_required
@permission_required('assets.add_mainasset', raise_exception=True)
def main_asset_new(request):
    return _main_asset_form(request, code=None)





@login_required
@permission_required('assets.change_mainasset', raise_exception=True)
def main_asset_edit(request, code):
    return _main_asset_form(request, code=code)


def _main_asset_form(request, code=None):
    ma = None
    if code:
        ma = get_object_or_404(MainAsset, code=code)

    if request.method == 'POST':
        try:
            if ma is None:
                ma = MainAsset()
                ma.code = request.POST['code']
            ma.name_ar = request.POST['name_ar']
            ma.name_en = request.POST.get('name_en', '')
            ma.depreciation_years = request.POST.get('depreciation_years', 0) or 0
            ma.save()
            messages.success(
                request,
                f'تم {"تعديل" if code else "إضافة"}  فئة اصل: {ma.name_ar}'
            )
            return redirect('main_assets_list')
        except Exception as e:
            messages.error(request, f'خطأ: {e}')

    return render(request, 'main_asset_form.html', {'ma': ma})


# ============================================================
# 10) حذف  فئة أصول
# ============================================================
@login_required
@permission_required('assets.delete_mainasset', raise_exception=True)
def main_asset_delete(request, code):
    ma = get_object_or_404(MainAsset, code=code)
    if request.method == 'POST':
        try:
            ma.delete()
            messages.success(request, 'تم حذف فئة الأصل  بنجاح')
        except Exception as e:
            messages.error(request, f'لا يمكن الحذف: {e}')
    return redirect('main_assets_list')


# ============================================================
# 11) مسح QR
# ============================================================

def scan_qr(request):
    return render(request, 'scan.html')

def api_locations(request):
    """API: يرجع المواقع التابعة لفرع معين + المواقع المركزية (للقاهرة فقط)"""
    
    branch_code = request.GET.get('branch', '')
    if not branch_code:
        return JsonResponse([], safe=False)

    # لو الفرع هو القاهرة HQ (01) أو القاهرة الإداري (02)
    if branch_code in ['01', '02']:
        # بنجيب مواقع الفرع ده + مواقع فرع 00 (المواقع المركزية)
        locations = Location.objects.filter(
            Q(branch_id=branch_code) | Q(branch_id='00')
        ).order_by('code').values('code', 'name')
    else:
        # أي فرع تاني، بنجيب مواقعه هو بس
        locations = Location.objects.filter(
            branch_id=branch_code
        ).order_by('code').values('code', 'name')
        
    return JsonResponse(list(locations), safe=False)




def api_categories(request):
    """API: يرجع مجموعات الأصول التابعة  فئة أصول  معين"""
    main_asset_code = request.GET.get('main_asset', '')
    categories = Category.objects.filter(
        main_asset_id=main_asset_code
    ).order_by('code')
    data = [
        {'id': c.id, 'code': c.code, 'name_ar': c.name_ar, 'full_code': c.full_code}
        for c in categories
    ]
    return JsonResponse(data, safe=False)


def api_sectors(request):
    """API: يرجع القطاعات الفرعية لمجموعة معينة"""
    group_code = request.GET.get('group', '')
    sectors = SectorItem.objects.filter(
        group_id=group_code
    ).order_by('code').values('code', 'name')
    return JsonResponse(list(sectors), safe=False)



# ============================================================
# إدارة السيارات (مستقلة)
# ============================================================

@login_required
def vehicles_list(request):
    """صفحة عرض السيارات"""
    from django.core.paginator import Paginator

    branch_filter = request.GET.get('branch', '')
    search_query = request.GET.get('q', '')
    insured_filter = request.GET.get('insured', '')
    efficiency_filter = request.GET.get('efficiency', '')
    
    vehicles = Vehicle.objects.select_related('branch', 'location')
    
    # فلتر الفرع
    if branch_filter:
        vehicles = vehicles.filter(branch_id=branch_filter)
        
    # البحث
    if search_query:
        vehicles = vehicles.filter(
            Q(manual_code__icontains=search_query) |
            Q(barcode__icontains=search_query) |
            Q(plate_number__icontains=search_query) |
            Q(chassis_number__icontains=search_query) |
            Q(motor_number__icontains=search_query) |
            Q(name__icontains=search_query)
        )
        
    # فلتر التأمين
    if insured_filter == 'yes':
        vehicles = vehicles.filter(is_insured=True)
    elif insured_filter == 'no':
        vehicles = vehicles.filter(is_insured=False)
        
    # فلتر الحالة الفنية
    if efficiency_filter:
        vehicles = vehicles.filter(efficiency=efficiency_filter)
        
    vehicles = vehicles.order_by('-created_at')

    # ===== إعداد الترقيم (Pagination) =====
    paginator = Paginator(vehicles, 20) # 20 سيارة في الصفحة
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    branches = Branch.objects.exclude(code='00').order_by('code')
    
    return render(request, 'vehicles_list.html', {
        'page_obj': page_obj, # غيرنا vehicles لـ page_obj
        'branches': branches,
        'branch_filter': branch_filter,
        'search_query': search_query,
        'insured_filter': insured_filter,
        'efficiency_filter': efficiency_filter,
        'efficiency_choices': Vehicle.EFFICIENCY_CHOICES,
    })


@login_required
@permission_required('assets.add_vehicle', raise_exception=True)
def vehicle_new(request):
    if request.method == 'POST':
        try:
            v = Vehicle()
            v.business_line_id = request.POST['business_line']
            v.branch_id = request.POST['branch']
            v.location_id = request.POST['location']
            v.sector_id = request.POST['sector']
            
            v.category_id = request.POST.get('category')
            category_obj = Category.objects.get(id=v.category_id)
            v.name = category_obj.name_ar
            
            v.plate_number = request.POST.get('car_plate_number', '')
            v.motor_number = request.POST.get('car_motor_number', '')
            v.chassis_number = request.POST.get('car_chassis_number', '')
            v.model_year = request.POST.get('car_model_year', '')
            
            v.efficiency = request.POST.get('efficiency', 'working')
            v.condition_type = request.POST.get('condition_type', 'new')
            v.is_insured = request.POST.get('is_insured') == 'on'
            v.notes = request.POST.get('notes', '')
            
            v.manual_code = request.POST.get('manual_code', '').strip()
            v.price = request.POST.get('price') or None
            v.purchase_date = request.POST.get('purchase_date') or None
            v.purchase_form_no = request.POST.get('purchase_form_no')
            v.possession_form_no = request.POST.get('possession_form_no')
            v.transfer_form_no = request.POST.get('transfer_form_no')
            v.disposal_form_no = request.POST.get('disposal_form_no')
            v.created_by = request.user
            v.save()
            messages.success(request, f'تم إضافة السيارة بنجاح: {v.manual_code}')
            return redirect('vehicles_list')
        except Exception as e:
            error_msg = str(e)
            if 'Duplicate entry' in error_msg:
                if 'manual_code' in error_msg:
                    messages.error(request, f'خطأ: كود السيارة ({v.manual_code}) مسجل بالفعل لسيارة أخرى!')
                elif 'plate_number' in error_msg:
                    messages.error(request, f'خطأ: رقم اللوحة ({v.plate_number}) مسجل بالفعل!')
                elif 'chassis_number' in error_msg:
                    messages.error(request, f'خطأ: رقم الشاسيه ({v.chassis_number}) مسجل بالفعل!')
                elif 'motor_number' in error_msg:
                    messages.error(request, f'خطأ: رقم الموتور ({v.motor_number}) مسجل بالفعل!')
                else:
                    messages.error(request, 'خطأ: هناك بيانات مكررة مسجلة بالفعل، يرجى مراجعتها.')
            else:
                messages.error(request, f'حدث خطأ غير متوقع: {e}')
            
    # GET
    selected_branch = request.GET.get('branch', '')
    selected_branch_obj = None
    if selected_branch:
        selected_branch_obj = Branch.objects.filter(code=selected_branch).first()

    if selected_branch:
        if selected_branch in ['01', '02']:
            locations = Location.objects.filter(
                Q(branch_id=selected_branch) | Q(branch_id='00')
            ).order_by('code')
        else:
            locations = Location.objects.filter(
                branch_id=selected_branch
            ).order_by('code')
    else:
        locations = Location.objects.all().order_by('code')

    vehicle_asset = get_object_or_404(MainAsset, code='005')
    categories = Category.objects.filter(main_asset=vehicle_asset).order_by('code')

    # لو فيه خطأ بنبعت الـ POST عشان الفورم ميفضاش
    context = {
        'form_data': request.POST if request.method == 'POST' else None,
        'business_lines': BusinessLine.objects.all(),
        'branches': Branch.objects.exclude(code='00').order_by('code'),
        'locations': locations,
        'sector_groups': SectorGroup.objects.all().order_by('code'),
        'sectors': SectorItem.objects.all().order_by('code'),
        'selected_branch_obj': selected_branch_obj,
        'categories': categories,
        'efficiency_choices': Vehicle.EFFICIENCY_CHOICES,
        'condition_choices': Vehicle.CONDITION_CHOICES,
    }
    return render(request, 'vehicle_form.html', context)


@login_required
@permission_required('assets.change_vehicle', raise_exception=True)
def vehicle_edit(request, pk):
    v = get_object_or_404(Vehicle, pk=pk)

    if request.method == 'POST':
        try:
            v.business_line_id = request.POST['business_line']
            v.branch_id = request.POST['branch']
            v.location_id = request.POST['location']
            v.sector_id = request.POST['sector']
            
            v.category_id = request.POST.get('category')
            category_obj = Category.objects.get(id=v.category_id)
            v.name = category_obj.name_ar
            
            v.plate_number = request.POST.get('car_plate_number', '')
            v.motor_number = request.POST.get('car_motor_number', '')
            v.chassis_number = request.POST.get('car_chassis_number', '')
            v.model_year = request.POST.get('car_model_year', '')
            
            v.efficiency = request.POST.get('efficiency', 'working')
            v.condition_type = request.POST.get('condition_type', 'new')
            v.is_insured = request.POST.get('is_insured') == 'on'
            v.notes = request.POST.get('notes', '')
            
            v.manual_code = request.POST.get('manual_code', '').strip()
            v.price = request.POST.get('price') or None
            v.purchase_date = request.POST.get('purchase_date') or None
            v.purchase_form_no = request.POST.get('purchase_form_no')
            v.possession_form_no = request.POST.get('possession_form_no')
            v.transfer_form_no = request.POST.get('transfer_form_no')
            v.disposal_form_no = request.POST.get('disposal_form_no')
            v.save()
            messages.success(request, f'تم تعديل السيارة بنجاح: {v.manual_code}')
            return redirect('vehicle_detail', pk=v.id)
        except Exception as e:
            error_msg = str(e)
            if 'Duplicate entry' in error_msg:
                if 'manual_code' in error_msg:
                    messages.error(request, f'خطأ: كود السيارة ({v.manual_code}) مسجل بالفعل لسيارة أخرى!')
                elif 'plate_number' in error_msg:
                    messages.error(request, f'خطأ: رقم اللوحة ({v.plate_number}) مسجل بالفعل!')
                elif 'chassis_number' in error_msg:
                    messages.error(request, f'خطأ: رقم الشاسيه ({v.chassis_number}) مسجل بالفعل!')
                elif 'motor_number' in error_msg:
                    messages.error(request, f'خطأ: رقم الموتور ({v.motor_number}) مسجل بالفعل!')
                else:
                    messages.error(request, 'خطأ: هناك بيانات مكررة مسجلة بالفعل، يرجى مراجعتها.')
            else:
                messages.error(request, f'حدث خطأ غير متوقع: {e}')

    # GET
    selected_branch_obj = v.branch
    vehicle_asset = get_object_or_404(MainAsset, code='005')
    categories = Category.objects.filter(main_asset=vehicle_asset).order_by('code')

    context = {
        'vehicle': v,
        'form_data': request.POST if request.method == 'POST' else None, # لو فيه خطأ بنبعت الـ POST
        'business_lines': BusinessLine.objects.all(),
        'branches': Branch.objects.exclude(code='00').order_by('code'),
        'locations': Location.objects.all().order_by('code'),
        'sector_groups': SectorGroup.objects.all().order_by('code'),
        'sectors': SectorItem.objects.all().order_by('code'),
        'selected_branch_obj': selected_branch_obj,
        'categories': categories,
        'efficiency_choices': Vehicle.EFFICIENCY_CHOICES,
        'condition_choices': Vehicle.CONDITION_CHOICES,
    }
    return render(request, 'vehicle_form.html', context)



@login_required
@permission_required('assets.delete_vehicle', raise_exception=True)
def vehicle_delete(request, pk):
    """حذف سيارة"""
    v = get_object_or_404(Vehicle, pk=pk)
    
    if request.method == 'POST':
        v.delete()
        messages.success(request, f'تم حذف السيارة {v.manual_code} بنجاح')
        return redirect('vehicles_list')
        
    # عرض صفحة التأكيد
    return render(request, 'vehicle_delete_confirm.html', {'vehicle': v})


@login_required
def vehicle_detail(request, pk):
    """عرض تفاصيل سيارة"""
    vehicle = get_object_or_404(Vehicle, pk=pk)
    return render(request, 'vehicle_detail.html', {
        'vehicle': vehicle,
    })

# ============================================================
# الحركات (Asset Movements)
# ============================================================
@login_required
def movements_list(request):
    """صفحة عرض كل الحركات"""
    from django.core.paginator import Paginator
    
    from_branch = request.GET.get('from_branch', '')
    to_branch = request.GET.get('to_branch', '')
    
    movements = AssetMovement.objects.select_related(
        'category_type', 'vehicle', 'from_branch', 'to_branch', 'from_location', 'to_location', 'created_by'
    ).order_by('-movement_date')
    
    if from_branch:
        movements = movements.filter(from_branch_id=from_branch)
    if to_branch:
        movements = movements.filter(to_branch_id=to_branch)
        
    # تجهيز الترقيم (20 حركة في كل صفحة)
    paginator = Paginator(movements, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
        
    branches = Branch.objects.exclude(code='00').order_by('code')

    return render(request, 'movements_list.html', {
        'page_obj': page_obj, # <--- غيرنا movements لـ page_obj
        'branches': branches,
        'from_branch': from_branch,
        'to_branch': to_branch,
    })


@login_required
@permission_required('assets.add_assetmovement', raise_exception=True)
def vehicle_movement_add(request, pk):
    """إضافة حركة جديدة لسيارة"""
    vehicle = get_object_or_404(Vehicle, pk=pk)
    
    if request.method == 'POST':
        try:
            m = AssetMovement()
            m.vehicle = vehicle
            m.movement_type = request.POST['movement_type']
            m.created_by = request.user
            # "من" بتاخد بيانات السيارة الحالية أوتوماتيك
            m.from_branch = vehicle.branch
            m.from_location = vehicle.location
            
            movement_type = m.movement_type

            # 1. لو نقل بين فروع
                        # 1. لو نقل بين فروع
            if movement_type == 'transfer_branch':
                m.to_branch_id = request.POST.get('to_branch')
                to_location = request.POST.get('to_location')
                
                vehicle.branch_id = m.to_branch_id
                
                if to_location:
                    m.to_location_id = to_location
                    vehicle.location_id = to_location
                elif m.to_branch_id:
                    # لو نقل فرع ومختارش موقع، بنجيب أول موقع في الفرع الجديد
                    new_loc = Location.objects.filter(branch_id=m.to_branch_id).first()
                    if new_loc:
                        m.to_location_id = new_loc.code
                        vehicle.location_id = new_loc.code
                    else:
                        m.to_location_id = None
                
            # 2. لو نقل بين مواقع
            elif movement_type == 'transfer_location':
                m.to_branch = vehicle.branch
                m.to_location_id = request.POST.get('to_location')
                
                if m.to_location_id: vehicle.location_id = m.to_location_id
                
            # 3. إدخال للصيانة
            elif movement_type == 'maintenance':
                vehicle.efficiency = 'under_repair'
                
            # 4. استلام من الصيانة
                        # 4. استلام من الصيانة
            elif movement_type == 'return_maintenance':
                new_efficiency = request.POST.get('efficiency_after')
                if new_efficiency:
                    vehicle.efficiency = new_efficiency
                else:
                    vehicle.efficiency = 'working'
                
            # 5. إهلاك / إخراج من الخدمة
            elif movement_type == 'dispose':
                vehicle.efficiency = 'excluded'
                m.to_branch = None
                m.to_location = None
                
            # تحديث الطابق لو تم اختياره في حركات النقل
            to_floor = request.POST.get('to_floor')
            if to_floor and movement_type in ['transfer_branch', 'transfer_location']:
                vehicle.floor_id = to_floor
            
            m.notes = request.POST.get('notes', '')
            m.save()
            
            # تحديث الباركود والـ QR لو كانت حركة نقل (عشان الكود بيتغير)
            if movement_type in ['transfer_branch', 'transfer_location']:
                import os
                
                if vehicle.qr_code:
                    old_qr_path = vehicle.qr_code.replace('/media/', '')
                    old_qr_full = os.path.join(settings.MEDIA_ROOT, old_qr_path)
                    if os.path.exists(old_qr_full):
                        try:
                            os.remove(old_qr_full)
                        except Exception:
                            pass
                
                vehicle.qr_code = '' # تصفير الـ QR عشان الـ save() تولد واحد جديد
                vehicle.save()
                messages.success(request, f'تم النقل بنجاح وتحديث الباركود الخاص بالسيارة.')
            else:
                vehicle.save()
                messages.success(request, 'تم تسجيل الحركة وتحديث حالة السيارة بنجاح')
                
            return redirect('vehicle_detail', pk=vehicle.id)
        except Exception as e:
            messages.error(request, f'خطأ: {e}')

    # GET
    
    # تعديل جلب المواقع عشان تشمل مواقع 00 لو إحنا في القاهرة
    if str(vehicle.branch_id) in ['01', '02']:
        current_locations = Location.objects.filter(
            Q(branch_id=vehicle.branch_id) | Q(branch_id='00')
        ).order_by('code')
    else:
        current_locations = Location.objects.filter(
            branch_id=vehicle.branch_id
        ).order_by('code')

    floors = Floor.objects.all().order_by('code')

    custom_movements = [
        ('transfer_branch', 'نقل من فرع لفرع'),
        ('transfer_location', 'نقل من موقع لموقع (داخل نفس الفرع)'),
        ('maintenance', 'إدخال للصيانة'),
        ('return_maintenance', 'استلام من الصيانة'),
        ('dispose', 'إستبعاد'),
    ]

    return render(request, 'vehicle_movement_form.html', {
        'vehicle': vehicle,
        'branches': Branch.objects.exclude(code='00').order_by('code'),
        'current_locations': current_locations,
        'movement_choices': custom_movements,
        'efficiency_choices': Vehicle.EFFICIENCY_CHOICES,
    })


RETURN_MAINTENANCE_EFFICIENCY_CHOICES = [
    ('working', 'يعمل بكفاءة'),
    ('working_50', 'كفاءة 50%'),
    ('not_working_after_repair', 'لا يعمل بعد الإصلاح'),
    ('damaged', 'تالف'),
]


@login_required
@permission_required('assets.add_assetmovement', raise_exception=True)
def movement_add(request, ct_id):
    """إضافة حركة جديدة لنوع أصل"""
    ct = get_object_or_404(CategoryType, pk=ct_id)
    
    if request.method == 'POST':
        try:
            m = AssetMovement()
            m.category_type = ct
            m.movement_type = request.POST['movement_type']
            
            # 1. حفظ (من) البيانات الحالية للأصل قبل أي تغيير
            m.from_branch = ct.branch
            m.from_location = ct.location

            movement_type = m.movement_type
            m.created_by = request.user
            
            # 2. لو الحركة نقل بين فروع أو مواقع
            if movement_type in ['transfer_branch', 'transfer_location']:
                if movement_type == 'transfer_branch':
                    m.to_branch_id = request.POST.get('to_branch')
                    ct.branch_id = m.to_branch_id
                
                to_location = request.POST.get('to_location')
                if to_location:
                    m.to_location_id = to_location
                    ct.location_id = to_location
                elif movement_type == 'transfer_branch' and m.to_branch_id:
                    new_loc = Location.objects.filter(branch_id=m.to_branch_id).first()
                    if new_loc:
                        m.to_location_id = new_loc.code
                        ct.location_id = new_loc.code
                
                to_floor = request.POST.get('to_floor')
                m.to_floor_id = to_floor
                if to_floor: 
                    ct.floor_id = to_floor
                
                m.to_sector_id = request.POST.get('to_sector')
                if m.to_sector_id: 
                    ct.sector_id = m.to_sector_id
                    
                m.to_room = request.POST.get('to_room')
                if m.to_room: 
                    ct.room_number = m.to_room
                    
                m.to_possession = request.POST.get('to_possession')
                
                # تحديث الـ QR
                import os
                from django.conf import settings
                if ct.qr_code:
                    old_qr_path = ct.qr_code.replace('/media/', '')
                    old_qr_full = os.path.join(settings.MEDIA_ROOT, old_qr_path)
                    if os.path.exists(old_qr_full):
                        try:
                            os.remove(old_qr_full)
                        except Exception:
                            pass
                ct.qr_code = '' 
                ct.save()

            # 3. إدخال للصيانة (الأصل بيسيب الفرع)
            elif movement_type == 'maintenance':
                ct.efficiency = 'under_repair'
                ct.save()
                m.to_branch = None 
                m.to_location = None

            # 4. استلام من الصيانة (الأصل بيرجع للفرع)
            elif movement_type == 'return_maintenance':
                new_efficiency = request.POST.get('efficiency_after')
                allowed_values = [v for v, l in RETURN_MAINTENANCE_EFFICIENCY_CHOICES]
                
                if new_efficiency in allowed_values:
                    ct.efficiency = new_efficiency
                else:
                    ct.efficiency = 'working'
                ct.save()
                
                # هنا بنسجل إنه رجع للفرع الحالي
                m.to_branch = ct.branch
                m.to_location = ct.location
                
            # 5. استبعاد (خارج الخدمة)
            elif movement_type == 'dispose':
                ct.efficiency = 'excluded'
                ct.save()
                m.to_branch = None
                m.to_location = None

            m.notes = request.POST.get('notes', '')
            m.save()
            
            messages.success(request, 'تم تسجيل الحركة بنجاح')
            return redirect('category_type_detail', pk=ct.id)
        except Exception as e:
            # بنطبع الخطأ في الـ Terminal عشان نشوفه
            import traceback
            traceback.print_exc()
            messages.error(request, f'خطأ: {e}')

    # GET
    from django.db.models import Q
    
    if str(ct.branch_id) in ['01', '02']:
        current_locations = Location.objects.filter(
            Q(branch_id=ct.branch_id) | Q(branch_id='00')
        ).order_by('code')
    else:
        current_locations = Location.objects.filter(
            branch_id=ct.branch_id
        ).order_by('code')

    floors = Floor.objects.all().order_by('code')
    sectors = SectorItem.objects.all().order_by('code')

    custom_movements = [
        ('transfer_branch', 'نقل من فرع لفرع'),
        ('transfer_location', 'نقل من موقع لموقع (داخل نفس الفرع)'),
        ('maintenance', 'إدخال للصيانة'),
        ('return_maintenance', 'استلام من الصيانة'),
        ('dispose', 'استبعاد'),
    ]

    return render(request, 'movement_form.html', {
        'ct': ct,
        'branches': Branch.objects.exclude(code='00').order_by('code'),
        'current_locations': current_locations,
        'floors': floors,
        'sectors': sectors,
        'sector_groups': SectorGroup.objects.all().order_by('code'),
        'movement_choices': custom_movements,
        'efficiency_choices': RETURN_MAINTENANCE_EFFICIENCY_CHOICES,
    })



@never_cache
@login_required
def dashboard(request):
    """صفحة الداشبورد الشاملة"""
    from django.db.models import Sum
    from apps.assets.models import CategoryType, MainAsset, Vehicle
    from apps.reference.models import Branch

    branches = Branch.objects.exclude(code='00').order_by('code')
    
    dashboard_data = []
    total_system_value = 0
    total_system_types = 0
    
    for b in branches:
        # 1. حساب إجمالي القيمة الدفترية للفرع بالكامل (للفئات)
        branch_types = CategoryType.objects.filter(branch=b)
        branch_value = sum(asset.book_value for asset in branch_types if asset.book_value)
        total_system_types += branch_types.count()
        
        # 2. تجميع المبالغ حسب فئة الأصل (MainAsset) داخل الفرع
        assets_summary = []
        main_assets_in_branch = MainAsset.objects.filter(
            categories__types__branch=b
        ).distinct().order_by('code')
        
        for ma in main_assets_in_branch:
            ma_qs = CategoryType.objects.filter(branch=b, category__main_asset=ma)
            # بنجمع صافي القيمة الدفترية
            ma_value = sum(asset.book_value for asset in ma_qs if asset.book_value)
            ma_count = ma_qs.count()
            
            assets_summary.append({
                'main_asset': ma,
                'total_value': ma_value,
                'total_count': ma_count,
            })
            
        # 3. تجميع بيانات السيارات الخاصة بالفرع
        vehicles_qs = Vehicle.objects.filter(branch=b)
        vehicles_count = vehicles_qs.count()
        # بنجمع صافي القيمة الدفترية للسيارات
        vehicles_value = sum(v.book_value for v in vehicles_qs if v.book_value)
        
        # نضيف قيمة السيارات لإجمالي الفرع ولإجمالي النظام
        branch_value += vehicles_value 
        total_system_value += branch_value 

        dashboard_data.append({
            'branch': b,
            'branch_value': branch_value,
            'assets_summary': assets_summary,
            'vehicles_count': vehicles_count,
            'vehicles_value': vehicles_value,
        })
        
    context = {
        'dashboard_data': dashboard_data,
        'total_system_value': total_system_value,
        'total_system_types': total_system_types,
        'total_branches': branches.count(),
    }
    return render(request, 'dashboard.html', context)
@login_required
def branch_financial_detail(request, branch_code):
    """صفحة تفاصيل الفرع المالية (المجموعات وأنواع الأصول)"""
    from apps.assets.models import CategoryType, MainAsset, Category, Vehicle
    from apps.reference.models import Branch

    branch = get_object_or_404(Branch, code=branch_code)
    
    # 1. جلب فئات الأصول في الفرع
    main_assets_in_branch = MainAsset.objects.filter(
        categories__types__branch=branch
    ).distinct().order_by('code')

    main_assets_data = []
    total_branch_value = 0

    for ma in main_assets_in_branch:
        categories_in_branch = Category.objects.filter(
            main_asset=ma,
            types__branch=branch
        ).distinct().order_by('code')

        categories_data = []
        ma_total_value = 0
        
        for cat in categories_in_branch:
            types_qs = CategoryType.objects.filter(branch=branch, category=cat).order_by('name_ar')
            types_count = types_qs.count()
            
            # تجميع صافي القيمة الدفترية للمجموعة
                        # تجميع صافي القيمة الدفترية للمجموعة (بعد تقريب كل أصل)
            cat_value = sum(round(asset.book_value, 2) for asset in types_qs if asset.book_value)
            
            ma_total_value += cat_value
            total_branch_value += cat_value

            # تجميع تفاصيل كل نوع أصل (الاسم، الكود، صافي القيمة)
            types_list = []
            for t in types_qs:
                types_list.append({
                    'code': t.full_code,
                    'name': t.name_ar,
                    'price': t.book_value or 0, # <--- بنعرض القيمة الدفترية هنا
                })

            categories_data.append({
                'category': cat,
                'types_count': types_count,
                'total_price': cat_value,
                'types_list': types_list,
            })

        main_assets_data.append({
            'main_asset': ma,
            'categories': categories_data,
            'ma_total_value': ma_total_value,
        })

    # 2. جلب السيارات وحساب صافي القيمة الدفترية
    vehicles_qs = Vehicle.objects.filter(branch=branch).order_by('-created_at')
    vehicles_count = vehicles_qs.count()
    
    # تجميع صافي القيمة الدفترية للسيارات
        # تجميع صافي القيمة الدفترية للسيارات (بعد التقريب)
    vehicles_value = sum(round(v.book_value, 2) for v in vehicles_qs if v.book_value)

    total_branch_value += vehicles_value

    # تجميع تفاصيل السيارات
    vehicles_list = []
    for v in vehicles_qs:
        vehicles_list.append({
            'code': v.manual_code,
            'name': v.name,
            'plate': v.plate_number,
            'price': v.book_value or 0, # <--- بنعرض القيمة الدفترية هنا
        })

    context = {
        'branch': branch,
        'main_assets_data': main_assets_data,
        'vehicles_count': vehicles_count,
        'vehicles_value': vehicles_value, 
        'vehicles_list': vehicles_list, 
        'total_branch_value': total_branch_value,
    }
    return render(request, 'branch_financial.html', context)





# ============================================================
# استيراد وتصدير الإكسيل (Bulk Import/Export)
# ============================================================

@login_required

def download_template(request, type):
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.styles import Font, PatternFill
    from apps.reference.models import Branch, Location, SectorItem, Floor, SectorGroup, BusinessLine
    from apps.assets.models import Category, MainAsset, CategoryType

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data"
    ws_lists = wb.create_sheet(title="Lists")
    ws_lists.sheet_state = 'hidden'

    if type == 'category_type':
        headers = [
            'خط الأعمال', 'الفرع', 'الموقع', 'مجموعة القطاعات', 'القطاع', 'الطابق', 
            'فئة الأصل', 'مجموعة الأصل', 'اسم نوع الأصل', 'الموديل', 'السيريال', 
            'رقم الغرفة', 'الحالة الفنية', 'حالة الاستحواذ', 'السعر', 'تاريخ الشراء', 
            'عدد سنوات الضمان', 'رقم نموذج طلب الشراء', 'رقم نموذج الحيازة', 
            'رقم نموذج نقل الحيازة', 'رقم نموذج الإستبعاد', 'ملاحظات'
        ]
        ws.append(headers)

        # 2. تجهيز القوائم المخفية (في الأعمدة M و N عشان نتجنب أي تداخل)
        lists_data = {
            'M': [f"{x.name} - {x.code}" for x in BusinessLine.objects.all()],
            'N': [f"{x.name} - {x.code}" for x in Branch.objects.exclude(code='00')],
            'O': [f"{x.name} - {x.code}" for x in Location.objects.all()],
            'P': [f"{x.name} - {x.code}" for x in SectorGroup.objects.all()],
            'Q': [f"{x.name} - {x.code}" for x in SectorItem.objects.all()],
            'R': [f"{x.name} - {x.code}" for x in Floor.objects.all()],
            'S': [f"{x.name_ar} - {x.code}" for x in MainAsset.objects.exclude(code='005')],
            'T': [f"{x.name_ar} - {x.code}" for x in Category.objects.all()],
            'U': ['يعمل بكفاءة', 'كفاءة 50%', 'صالح ولكن غير مستخدم', 'لا يعمل ويحتاج إلى إصلاح', 'لا يعمل بعد الإصلاح', 'لا يعمل وجارى الإصلاح', 'لا يعمل ولا يمكن إصلاحه', 'تالف'],
            'V': ['جديد', 'مستعمل'],
        }

        for col, items in lists_data.items():
            for i, item in enumerate(items, start=1):
                ws_lists[f'{col}{i}'] = item

        # 3. ربط الأعمدة بالقوائم (بأسماء الأعمدة في الصف الأول)
        col_mapping = {
            'خط الأعمال': 'M', 
            'الفرع': 'N', 
            'الموقع': 'O', 
            'مجموعة القطاعات': 'P', 
            'القطاع': 'Q', 
            'الطابق': 'R', 
            'فئة الأصل': 'S', 
            'مجموعة الأصل': 'T', 
            'الحالة الفنية': 'U', # هيربط بالحالة الفنية
            'حالة الاستحواذ': 'V'  # هيربط بحالة الاستحواذ
        }

        # بنجيب رقم العمود من اسمه في الصف الأول (بندور عليه)
        for col_name, list_col in col_mapping.items():
            col_idx = None
            for cell in ws[1]:
                if cell.value == col_name:
                    col_idx = cell.column_letter
                    break
            
            if col_idx:
                items = lists_data[list_col]
                dv = DataValidation(type="list", formula1=f"=Lists!${list_col}$1:${list_col}${len(items)}", allow_blank=True)
                ws.add_data_validation(dv)
                dv.add(f'{col_idx}2:{col_idx}500')

        filename = "template_category_types.xlsx"
    elif type == 'vehicle':
        # ==========================================
        # 2. تمبليت السيارات (21 عمود - مطابق للفورم بالظبط)
        # ==========================================
        headers = [
            'خط الأعمال', 'الفرع', 'الموقع', 'مجموعة القطاعات', 'القطاع',
            'كود السيارة', 'نوع السيارة', 'الحالة الفنية', 'حالة الاستحواذ',
            'أرقام لوحات السيارات', 'أرقام مواتير السيارات', 'أرقام شاسيهات السيارات',
            'موديل السيارات', 'السعر', 'تاريخ الشراء', 'مؤمَّن عليه ', 
            'رقم نموذج طلب الشراء', 'رقم نموذج الحيازة', 'رقم نموذج نقل الحيازة', 'رقم نموذج الإستبعاد', 'ملاحظات'
        ]
        ws.append(headers)

        # التعديل الجوهري هنا: بدأنا الحروف من M عشان نمنع تداخل القوائم نهائياً
        lists_data = {
            'M': [f"{x.name} - {x.code}" for x in BusinessLine.objects.all()],
            'N': [f"{x.name} - {x.code}" for x in Branch.objects.exclude(code='00')],
            'O': [f"{x.name} - {x.code}" for x in Location.objects.all()],
            'P': [f"{x.name} - {x.code}" for x in SectorGroup.objects.all()],
            'Q': [f"{x.name} - {x.code}" for x in SectorItem.objects.all()],
            'R': [f"{x.name_ar} - {x.code}" for x in Category.objects.filter(main_asset__code='005')], # نوع السيارة
            'S': ['يعمل بكفاءة', 'كفاءة 50%', 'صالح ولكن غير مستخدم', 'لا يعمل ويحتاج إلى إصلاح', 'لا يعمل بعد الإصلاح', 'لا يعمل وجارى الإصلاح', 'لا يعمل ولا يمكن إصلاحه', 'تالف'],
            'T': ['جديد', 'مستعمل'],
            'U': ['نعم', 'لا'] 
        }

        for col, items in lists_data.items():
            for i, item in enumerate(items, start=1):
                ws_lists[f'{col}{i}'] = item

        # ربط الأعمدة بالقوائم الجديدة (اللي بتبدأ من M)
        col_mapping = {
            'A': 'M', # خط الأعمال
            'B': 'N', # الفرع
            'C': 'O', # الموقع
            'D': 'P', # مجموعة القطاعات
            'E': 'Q', # القطاع
            'G': 'R', # نوع السيارة (تم التأكد إنه مربوط في العمود G مش F)
            'H': 'S', # الحالة الفنية
            'I': 'T', # حالة الاستحواذ
            'P': 'U'  #  مؤمَّن عليه
        }

        for excel_col, list_col in col_mapping.items():
            items = lists_data[list_col]
            dv = DataValidation(type="list", formula1=f"=Lists!${list_col}$1:${list_col}${len(items)}", allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f'{excel_col}2:{excel_col}500')

        filename = "template_vehicles.xlsx"

    # تنسيق الهيدر (ألوان وعرض الأعمدة)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid")
        ws.column_dimensions[cell.column_letter].width = 22

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename={filename}'
    wb.save(response)
    return response

@login_required
def add_menu(request, type):
    """صفحة اختيار الإضافة اليدوية أو الاستيراد"""
    return render(request, 'add_menu.html', {'type': type})





@login_required
def import_excel(request, type):
    if request.method == 'POST' and request.FILES.get('excel_file'):
        excel_file = request.FILES['excel_file']
        
        try:
            wb = openpyxl.load_workbook(excel_file)
            ws = wb.active
            errors = []
            valid_rows = [] 

            def get_code(val):
                if not val: return None
                return str(val).rsplit(' - ', 1)[-1].strip()

            for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                # تخطي السطور الفاضية تماماً
                if not row or not any(row): continue 
                
                try:

                    if type == 'category_type':
                        # 1. بنجيب الأكواد
                        bl_code = get_code(row[0])
                        branch_code = get_code(row[1])
                        loc_code = get_code(row[2])
                        sg_code = get_code(row[3])
                        sector_code = get_code(row[4])
                        floor_code = get_code(row[5])
                        ma_code = get_code(row[6])
                        cat_code = get_code(row[7])

                        # فحص إن الحقول الإجبارية مش فاضية
                        if not all([bl_code, branch_code, loc_code, sg_code, sector_code, floor_code, ma_code, cat_code]):
                            raise ValueError("يوجد حقول إجبارية فارغة في السطر.")

                        # 2. فحص إن الأكواد موجودة
                        try: bl = BusinessLine.objects.get(code=bl_code)
                        except: raise ValueError(f"خط الأعمال ({row[0]}) غير موجود.")
                            
                        try: branch = Branch.objects.get(code=branch_code)
                        except: raise ValueError(f"الفرع ({row[1]}) غير موجود.")
                            
                        try: location = Location.objects.get(code=loc_code)
                        except: raise ValueError(f"الموقع ({row[2]}) غير موجود.")
                            
                        # 3. فحص الترابط بين مجموعة القطاعات والقطاع
                        try: 
                            sector_group = SectorGroup.objects.get(code=sg_code)
                            sector = SectorItem.objects.get(code=sector_code, group=sector_group)
                        except SectorGroup.DoesNotExist:
                            raise ValueError(f"مجموعة القطاعات ({row[3]}) غير صحيحة.")
                        except SectorItem.DoesNotExist:
                            raise ValueError(f"القطاع ({row[4]}) غير موجود أو لا يتبع مجموعة القطاعات ({row[3]}).")
                            
                        try: floor = Floor.objects.get(code=floor_code)
                        except: raise ValueError(f"الطابق ({row[5]}) غير موجود.")
                            
                        try: main_asset = MainAsset.objects.get(code=ma_code)
                        except: raise ValueError(f"فئة الأصل ({row[6]}) غير موجودة.")

                        if main_asset.code == '005':
                            raise ValueError("لا يمكن استيراد سيارات (فئة 005) كأصول.")
                            
                        # 4. الفحص الأهم: الترابط بين فئة الأصل ومجموعة الأصل
                        try:
                            category = Category.objects.get(code=cat_code, main_asset=main_asset)
                        except Category.DoesNotExist:
                            raise ValueError(f"مجموعة الأصل ({row[7]}) غير موجودة أو لا تتبع فئة الأصل ({row[6]}).")
                        
                        # 5. الحالة والتاريخ (تغيرت أماكنهم بسبب إضافة الموديل والسيريال)
                        eff_text = str(row[12]).strip() # الحالة الفنية بقت في العمود 12
                        valid_eff = ['يعمل بكفاءة', 'كفاءة 50%', 'صالح ولكن غير مستخدم', 'لا يعمل ويحتاج إلى إصلاح', 'لا يعمل بعد الإصلاح', 'لا يعمل وجارى الإصلاح', 'لا يعمل ولا يمكن إصلاحه', 'تالف']
                        if eff_text not in valid_eff: raise ValueError(f"الحالة الفنية ({eff_text}) غير صحيحة.")

                        eff_code = 'working' 
                        if eff_text == 'كفاءة 50%': eff_code = 'working_50'
                        elif eff_text == 'صالح ولكن غير مستخدم': eff_code = 'valid_unused'
                        elif eff_text == 'لا يعمل ويحتاج إلى إصلاح': eff_code = 'needs_repair'
                        elif eff_text == 'لا يعمل بعد الإصلاح': eff_code = 'not_working_after_repair'
                        elif eff_text == 'لا يعمل وجارى الإصلاح': eff_code = 'under_repair'
                        elif eff_text == 'لا يعمل ولا يمكن إصلاحه': eff_code = 'not_repairable'
                        elif eff_text == 'تالف': eff_code = 'damaged'
                        
                        cond_text = str(row[13]).strip() # حالة الاستحواذ بقت في العمود 13
                        if cond_text == 'مستعمل': cond_code = 'used'
                        elif cond_text == 'جديد': cond_code = 'new'
                        else: raise ValueError(f"حالة الاستحواذ ({cond_text}) غير صحيحة.")

                        from datetime import datetime
                        raw_date = str(row[15]).split(' ')[0] if row[15] else '' # تاريخ الشراء بقي في العمود 15
                        purchase_date = None
                        if raw_date:
                            if '/' in raw_date:
                                try: purchase_date = datetime.strptime(raw_date, '%d/%m/%Y').date()
                                except: raise ValueError(f"تاريخ الشراء ({raw_date}) غير صحيح.")
                            else:
                                try: purchase_date = datetime.strptime(raw_date, '%Y-%m-%d').date()
                                except: raise ValueError(f"تاريخ الشراء ({raw_date}) غير صحيح.")

                        # 6. السيريال لازم يكون فريد
                        serial_number = str(row[10]).strip() if row[10] else None
                        if serial_number and CategoryType.objects.filter(serial_number=serial_number).exists():
                            raise ValueError(f"السيريال ({serial_number}) مسجل بالفعل لأصل آخر.")

                        valid_rows.append({
                            'type': 'category_type',
                            'business_line': bl, 'branch': branch, 'location': location,
                            'sector': sector, 'floor': floor, 'category': category,
                            'name_ar': str(row[8]).strip(), 
                            'model': str(row[9]).strip() if row[9] else None, # الموديل
                            'serial_number': serial_number, # السيريال
                            'room_number': str(row[11]).strip() if row[11] else None,
                            'efficiency': eff_code, 'condition_type': cond_code, 
                            'price': row[14] or None, 'purchase_date': purchase_date, 
                            'warranty_years': int(row[16] or 0),
                            'purchase_form_no': str(row[17] or ''),
                            'possession_form_no': str(row[18] or ''),
                            'transfer_form_no': str(row[19] or ''),
                            'disposal_form_no': str(row[20] or ''),
                            'notes': str(row[21] or ''),
                        })
                    elif type == 'vehicle':
                        # ===== الجزء الخاص بالسيارات =====
                        
                        # 1. التحقق من الحقول الإجبارية
                        # كود السيارة, نوع السيارة, اللوحة, الموتور, الشاسيه, الموديل, السعر, تاريخ الشراء, الحالة الفنية, حالة الاستحواذ
                        

                        manual_code = str(row[5]).strip()
                        
                        # التأكد إن كود السيارة أرقام فقط
                        if not manual_code.isdigit():
                            raise ValueError(f"كود السيارة ({manual_code}) يجب أن يكون أرقاماً فقط.")

                        if Vehicle.objects.filter(manual_code=manual_code).exists():
                            raise ValueError(f"كود السيارة ({manual_code}) مسجل بالفعل.")

                        # 2. باقي الحقول والبيانات
                        plate = str(row[9]).strip()
                        motor = str(row[10]).strip()
                        chassis = str(row[11]).strip()
                        if Vehicle.objects.filter(plate_number=plate).exists(): raise ValueError(f"اللوحة ({plate}) مسجلة.")
                        if Vehicle.objects.filter(motor_number=motor).exists(): raise ValueError(f"الموتور ({motor}) مسجل.")
                        if Vehicle.objects.filter(chassis_number=chassis).exists(): raise ValueError(f"الشاسيه ({chassis}) مسجل.")

                        bl_code = get_code(row[0]); branch_code = get_code(row[1]); loc_code = get_code(row[2])
                        sector_code = get_code(row[4]); cat_code = get_code(row[6])

                        try: bl = BusinessLine.objects.get(code=bl_code)
                        except: raise ValueError(f"خط الأعمال ({row[0]}) غير موجود.")
                        try: branch = Branch.objects.get(code=branch_code)
                        except: raise ValueError(f"الفرع ({row[1]}) غير موجود.")
                        try: location = Location.objects.get(code=loc_code)
                        except: raise ValueError(f"الموقع ({row[2]}) غير موجود.")
                        try: sector = SectorItem.objects.get(code=sector_code)
                        except: raise ValueError(f"القطاع ({row[4]}) غير موجود.")
                        try: category = Category.objects.get(code=cat_code, main_asset__code='005')
                        except: raise ValueError(f"نوع السيارة ({row[6]}) غير صحيح.")

                        # 3. التحقق من الحالة الفنية والاستحواذ
                        eff_text = str(row[7]).strip()
                        valid_eff = ['يعمل بكفاءة', 'كفاءة 50%', 'صالح ولكن غير مستخدم', 'لا يعمل ويحتاج إلى إصلاح', 'لا يعمل بعد الإصلاح', 'لا يعمل وجارى الإصلاح', 'لا يعمل ولا يمكن إصلاحه', 'تالف']
                        if eff_text not in valid_eff: raise ValueError(f"الحالة الفنية ({eff_text}) غير صحيحة.")
                        
                        eff_code = 'working' 
                        if eff_text == 'كفاءة 50%': eff_code = 'working_50'
                        elif eff_text == 'صالح ولكن غير مستخدم': eff_code = 'valid_unused'
                        elif eff_text == 'لا يعمل ويحتاج إلى إصلاح': eff_code = 'needs_repair'
                        elif eff_text == 'لا يعمل بعد الإصلاح': eff_code = 'not_working_after_repair'
                        elif eff_text == 'لا يعمل وجارى الإصلاح': eff_code = 'under_repair'
                        elif eff_text == 'لا يعمل ولا يمكن إصلاحه': eff_code = 'not_repairable'
                        elif eff_text == 'تالف': eff_code = 'damaged'

                        cond_text = str(row[8]).strip()
                        if cond_text == 'مستعمل': cond_code = 'used'
                        elif cond_text == 'جديد': cond_code = 'new'
                        else: raise ValueError(f"حالة الاستحواذ ({cond_text}) غير صحيحة.")

                        # التحقق من التأمين
                        insured_text = str(row[15]).strip()
                        if insured_text not in ['نعم', 'لا']: raise ValueError(f"خانة التأمين ({insured_text}) يجب أن تكون 'نعم' أو 'لا'.")

                        from datetime import datetime
                        raw_date = str(row[14]).split(' ')[0] if row[14] else ''
                        purchase_date = None
                        if raw_date:
                            if '/' in raw_date:
                                try: purchase_date = datetime.strptime(raw_date, '%d/%m/%Y').date()
                                except: raise ValueError(f"تاريخ الشراء ({raw_date}) غير صحيح.")
                            else:
                                try: purchase_date = datetime.strptime(raw_date, '%Y-%m-%d').date()
                                except: raise ValueError(f"تاريخ الشراء ({raw_date}) غير صحيح.")

                        valid_rows.append({
                            'type': 'vehicle',
                            'business_line': bl, 'branch': branch, 'location': location,
                            'sector': sector, 'category': category,
                            'manual_code': manual_code, 'name': category.name_ar, 
                            'efficiency': eff_code, 'condition_type': cond_code,
                            'plate_number': plate, 'motor_number': motor,
                            'chassis_number': chassis, 'model_year': str(row[12] or ''),
                            'price': row[13], 'purchase_date': purchase_date,
                            'is_insured': insured_text == 'نعم', 
                            'purchase_form_no': str(row[16] or ''),
                            'possession_form_no': str(row[17] or ''),
                            'transfer_form_no': str(row[18] or ''),
                            'disposal_form_no': str(row[19] or ''),
                            'notes': str(row[20] or ''),
                        })

                except ValueError as e:
                    errors.append(f"سطر {row_num}: {str(e)}")
                except Exception as e:
                    errors.append(f"سطر {row_num}: خطأ غير متوقع - {str(e)}")
            
            # لو فيه أخطاء، منحفظش أي حاجة
            if errors:
                error_msg = " | ".join(errors[:5])
                if len(errors) > 5: error_msg += f" ... و {len(errors)-5} أخطاء أخرى."
                messages.error(request, f'فشل الاستيراد! يرجى تصحيح الأخطاء: {error_msg}')
            else:
                # بنحفظ السطور واحدة واحدة، ولو حصل خطأ من الداتابيز بنمسكه ونترجمه
                for i, data in enumerate(valid_rows):
                    row_type = data.pop('type')
                    try:
                        if row_type == 'category_type':
                            ct = CategoryType(**data); ct.save()
                        elif row_type == 'vehicle':
                            v = Vehicle(**data); v.save()
                    except Exception as e:
                        if 'Duplicate entry' in str(e):
                            import re
                            match = re.search(r"Duplicate entry '(.+?)' for key '(.+?)'", str(e))
                            val = match.group(1) if match else "غير معروف"
                            field = match.group(2) if match else "غير معروف"
                            
                            if 'manual_code' in field: field_ar = "كود السيارة"
                            elif 'plate_number' in field: field_ar = "رقم اللوحة"
                            elif 'chassis_number' in field: field_ar = "رقم الشاسيه"
                            elif 'motor_number' in field: field_ar = "رقم الموتور"
                            else: field_ar = field

                            raise ValueError(f"القيمة ({val}) مسجلة بالفعل في {field_ar}.")
                        else:
                            raise ValueError(f"خطأ في حفظ البيانات: {str(e)}")

                messages.success(request, f'تم استيراد كل العناصر بنجاح ({len(valid_rows)}).')
                
            return redirect('dashboard')
            
        except Exception as e:
            messages.error(request, f'حدث خطأ في قراءة الملف: {e}')
            
    return render(request, 'import_excel.html', {'type': type})












# ============================================================
# تصدير البيانات إلى إكسيل (Export)
# ============================================================
@login_required
def export_types_excel(request):
    """تصدير أنواع الأصول إلى إكسيل مع الفلاتر"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from django.db.models import Q
    
    # 1. استقبال الفلاتر من الـ URL
    branch_filter = request.GET.get('branch', '')
    category_filter = request.GET.get('category', '')
    efficiency_filter = request.GET.get('efficiency', '')
    search_query = request.GET.get('q', '')
    
    # 2. جلب البيانات الأساسية
    types = CategoryType.objects.select_related(
        'branch', 'location', 'sector', 'floor', 'category__main_asset'
    )
    
    # 3. تطبيق الفلاتر
    if branch_filter:
        types = types.filter(branch_id=branch_filter)
    if category_filter:
        types = types.filter(category_id=category_filter)
    if efficiency_filter:
        types = types.filter(efficiency=efficiency_filter)
        # البحث
    if search_query:
        types = types.filter(
            Q(name_ar__icontains=search_query) |
            Q(name_en__icontains=search_query) |
            Q(full_code__icontains=search_query)|
            Q(room_number__icontains=search_query)|
            Q(model__icontains=search_query) |         # <--- البحث بالموديل
            Q(serial_number__icontains=search_query) |  # <--- البحث بالسيريال
            Q(purchase_form_no__icontains=search_query) |
            Q(possession_form_no__icontains=search_query) |
            Q(transfer_form_no__icontains=search_query) |
            Q(disposal_form_no__icontains=search_query)
        )
        
    types = types.order_by('-created_at')

    # 4. إنشاء ملف الإكسيل
    wb = Workbook()
    ws = wb.active
    ws.title = "أنواع الأصول"
    
    # العناوين (ضفنا الموديل والسيريال)
    headers = [
        'كود الأصل', 'خط الأعمال', 'الفرع', 'الموقع', 'القطاع', 'الطابق',
        'فئة الأصل', 'مجموعة الأصل', 'اسم نوع الأصل', 'الموديل', 'السيريال', 'الحالة الفنية',
        'حالة الاستحواذ', 'السعر', 'تاريخ الشراء', 'ملاحظات', 'رقم الغرفة', 
        'الضمان (سنوات)', 'نموذج الشراء', 'نموذج الحيازة', 'نموذج النقل', 'نموذج الاستبعاد'
    ]
    ws.append(headers)

    # تنسيق الهيدر
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid")
        ws.column_dimensions[cell.column_letter].width = 20

    # البيانات
    for t in types:
        ws.append([
            t.full_code,
            t.business_line.name,
            t.branch.name,
            t.location.name,
            t.sector.name,
            t.floor.name if t.floor else '-',
            t.category.main_asset.name_ar,
            t.category.name_ar,
            t.name_ar,
            t.model if t.model else '-',          # <--- الموديل
            t.serial_number if t.serial_number else '-', # <--- السيريال
            t.get_efficiency_display(),
            t.get_condition_type_display(),
            t.price if t.price else '-',
            t.purchase_date.strftime('%Y-%m-%d') if t.purchase_date else '-',
            t.notes,
            t.room_number if t.room_number else '-',
            t.warranty_years,
            t.purchase_form_no if t.purchase_form_no else '-',
            t.possession_form_no if t.possession_form_no else '-',
            t.transfer_form_no if t.transfer_form_no else '-',
            t.disposal_form_no if t.disposal_form_no else '-',
        ])

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=assets_export.xlsx'
    wb.save(response)
    return response






@login_required
def export_vehicles_excel(request):
    """تصدير السيارات إلى إكسيل مع الفلاتر"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from django.db.models import Q

    # 1. استقبال الفلاتر
    branch_filter = request.GET.get('branch', '')
    efficiency_filter = request.GET.get('efficiency', '')
    insured_filter = request.GET.get('insured', '')
    search_query = request.GET.get('q', '')
    
    # 2. جلب البيانات الأساسية
    vehicles = Vehicle.objects.select_related('branch', 'location', 'sector', 'category')
    
    # 3. تطبيق الفلاتر
    # فلتر الفرع
    if branch_filter:
        vehicles = vehicles.filter(branch_id=branch_filter)
        
    # فلتر الحالة الفنية
    if efficiency_filter:
        vehicles = vehicles.filter(efficiency=efficiency_filter)
        
    # فلتر التأمين
    if insured_filter == 'yes':
        vehicles = vehicles.filter(is_insured=True)
    elif insured_filter == 'no':
        vehicles = vehicles.filter(is_insured=False)
        
    # فلتر البحث
    if search_query:
        vehicles = vehicles.filter(
            Q(manual_code__icontains=search_query) |
            Q(barcode__icontains=search_query) |
            Q(plate_number__icontains=search_query) |
            Q(chassis_number__icontains=search_query) |
            Q(motor_number__icontains=search_query) |
            Q(name__icontains=search_query)
        )
        
    vehicles = vehicles.order_by('-created_at')

    # 4. إنشاء ملف الإكسيل
    wb = Workbook()
    ws = wb.active
    ws.title = "السيارات"
    
    headers = [
        'الباركود', 'كود السيارة', 'الفرع', 'الموقع', 'القطاع',
        'اسم السيارة', 'رقم اللوحة', 'رقم الموتور', 'رقم الشاسيه',
        'الموديل', 'الحالة الفنية', 'حالة الاستحواذ', 'السعر', 'تاريخ الشراء', 'التأمين', 
        'نموذج طلب الشراء', 'نموذج الحيازة', 'نموذج نقل الحيازة', 'نموذج الاستبعاد', 'ملاحظات'
    ]
    ws.append(headers)

    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid")
        ws.column_dimensions[cell.column_letter].width = 20

    for v in vehicles:
        ws.append([
            v.barcode,
            v.manual_code,
            v.branch.name,
            v.location.name,
            v.sector.name,
            v.name,
            v.plate_number,
            v.motor_number,
            v.chassis_number,
            v.model_year,
            v.get_efficiency_display(),
            v.get_condition_type_display(),
            v.price if v.price else '-',
            v.purchase_date.strftime('%Y-%m-%d') if v.purchase_date else '-',
            'نعم' if v.is_insured else 'لا',
            v.purchase_form_no if v.purchase_form_no else '-',
            v.possession_form_no if v.possession_form_no else '-',
            v.transfer_form_no if v.transfer_form_no else '-',
            v.disposal_form_no if v.disposal_form_no else '-',
            v.notes
        ])

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=vehicles_export.xlsx'
    wb.save(response)
    return response



@login_required
def export_movements_excel(request):
    """تصدير سجل الحركات إلى إكسيل"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from django.db.models import Q

    from_branch = request.GET.get('from_branch', '')
    to_branch = request.GET.get('to_branch', '')
    
    movements = AssetMovement.objects.select_related(
        'category_type', 'vehicle', 'from_branch', 'to_branch', 'from_location', 'to_location'
    ).order_by('-movement_date')
    
    # بنطبق نفس الفلاتر اللي في الصفحة
    if from_branch:
        movements = movements.filter(from_branch_id=from_branch)
    if to_branch:
        movements = movements.filter(to_branch_id=to_branch)

    wb = Workbook()
    ws = wb.active
    ws.title = "سجل الحركات"
    
    # العناوين
    headers = [
        'التاريخ', 'كود الأصل / السيارة', 'نوع الحركة', 
        'من (فرع)', 'من (موقع)', 'إلى (فرع)', 'إلى (موقع)', 'ملاحظات'
    ]
    ws.append(headers)

    # تنسيق الهيدر
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid")
        ws.column_dimensions[cell.column_letter].width = 20

    # البيانات
    for m in movements:
        code = m.category_type.full_code if m.category_type else m.vehicle.barcode
        
        ws.append([
            m.movement_date.strftime('%Y-%m-%d'),
            code,
            m.get_movement_type_display(),
            m.from_branch.name if m.from_branch else '-',
            m.from_location.name if m.from_location else '-',
            m.to_branch.name if m.to_branch else '-',
            m.to_location.name if m.to_location else '-',
            m.notes
        ])

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=movements_export.xlsx'
    wb.save(response)
    return response



@login_required
def excluded_assets_list(request):
    """صفحة عرض الأصول المستبعدة وتاريخ الاستبعاد"""
    from django.db.models import OuterRef, Subquery
    
    # بنجيب تاريخ الاستبعاد لكل أصل من سجل الحركات
    last_disposal_date = AssetMovement.objects.filter(
        category_type=OuterRef('pk'), 
        movement_type='dispose'
    ).order_by('-movement_date').values('movement_date')[:1]

    # بنجيب الأصول اللي حالتها (excluded) وبنحط تاريخ الاستبعاد جنبها
    excluded_types = CategoryType.objects.filter(
        efficiency='excluded'
    ).annotate(
        disposal_date=Subquery(last_disposal_date)
    ).select_related('branch', 'category__main_asset').order_by('-disposal_date')

    # نفس الحاجة للسيارات (لو حابب تضيفها)
    last_vehicle_disposal = AssetMovement.objects.filter(
        vehicle=OuterRef('pk'), 
        movement_type='dispose'
    ).order_by('-movement_date').values('movement_date')[:1]

    excluded_vehicles = Vehicle.objects.filter(
        efficiency='excluded'
    ).annotate(
        disposal_date=Subquery(last_vehicle_disposal)
    ).select_related('branch', 'category__main_asset').order_by('-disposal_date')

    context = {
        'excluded_types': excluded_types,
        'excluded_vehicles': excluded_vehicles,
    }
    return render(request, 'excluded_assets.html', context)



@login_required
def report_asset_register(request):
    from datetime import datetime
    from django.db.models import Q
    
    # استقبال التواريخ
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')
    
    assets = CategoryType.objects.select_related(
        'branch', 'location', 'floor', 'category__main_asset'
    ).exclude(efficiency='excluded') # استثناء المستبعدين
    
    # تطبيق فلتر التاريخ
    if start_date_str and end_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        
        # بنجيب الأصول اللي اتشرت في الرينج بس
        assets = assets.filter(purchase_date__range=[start_date, end_date])
    else:
        start_date = None
        end_date = None

    # تجهيز البيانات وحساب الإهلاك لكل أصل
    report_data = []
    for asset in assets:
        if start_date and end_date:
            monthly_dep, acc_dep, book_value = asset.get_depreciation_for_period(start_date, end_date)
        else:
            # لو مفيش تواريخ، نحسب لحد النهاردة
            from datetime import date
            monthly_dep, acc_dep, book_value = asset.get_depreciation_for_period(asset.purchase_date, date.today())
            
        report_data.append({
            'asset': asset,
            'monthly_dep': monthly_dep,
            'acc_dep': acc_dep,
            'book_value': book_value,
        })
     
    return render(request, 'reports/asset_register.html', {
        'report_data': report_data,
        'start_date': start_date_str,
        'end_date': end_date_str,
    })







# ============================================================
# نظام الجرد (Inventory)
# ============================================================

from .models import InventorySession, InventoryItem
from django.utils import timezone

@login_required
def inventory_list(request):
    """صفحة عرض كل جلسات الجرد"""
    from django.core.paginator import Paginator
    
    sessions = InventorySession.objects.all().order_by('-start_date')
    
    # تجهيز الترقيم (10 جلسات في كل صفحة)
    paginator = Paginator(sessions, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'inventory_list.html', {'page_obj': page_obj})



@never_cache
@login_required
@permission_required('assets.add_inventorysession', raise_exception=True)
def inventory_create(request):
    """صفحة إنشاء جلسة جرد جديدة"""
    selected_branch = request.GET.get('branch', '')
    
    # 1. بنشوف لو فيه جلسة جرد مفتوحة حالياً (عشان نظهرها في الصفحة)
    active_session = InventorySession.objects.filter(status='open').first()

    if request.method == 'POST':
        branch_code = request.POST.get('branch')
        location_code = request.POST.get('location')
        
        branch_id = branch_code if branch_code else None
        location_id = location_code if location_code else None

        # 2. لو فيه جلسة مفتوحة، نرفض العملية
        if active_session:
            messages.error(request, 'عذراً، لا يمكن بدء جرد جديد لوجود جلسة جرد أخرى مفتوحة. يرجى إغلاق الجلسة الحالية أولاً.')
            return redirect(request.path + f"?branch={selected_branch}" if selected_branch else request.path)

        # إنشاء جلسة الجرد
        session = InventorySession.objects.create(
            branch_id=branch_id,
            location_id=location_id,
            created_by=request.user if request.user.is_authenticated else None
        )
        
        messages.success(request, f'تم بدء جلسة جرد جديدة.')
        return redirect('inventory_scan', session_id=session.id)

    # GET: تجهيز البيانات للفورم
    branches = Branch.objects.exclude(code='00').order_by('code')
    locations = Location.objects.all().order_by('code')
    
    selected_branch_obj = None
    if selected_branch:
        selected_branch_obj = Branch.objects.filter(code=selected_branch).first()
        if selected_branch in ['01', '02']:
            locations = Location.objects.filter(Q(branch_id=selected_branch) | Q(branch_id='00')).order_by('code')
        else:
            locations = Location.objects.filter(branch_id=selected_branch).order_by('code')

    context = {
        'branches': branches,
        'locations': locations,
        'selected_branch': selected_branch,
        'selected_branch_obj': selected_branch_obj,
        'active_session': active_session, # <--- بنبعت الجلسة الشغالة للـ HTML
    }
    return render(request, 'inventory_create.html', context)


@login_required
def inventory_detail(request, session_id):
    """صفحة عرض نتائج الجرد"""
    from django.core.paginator import Paginator
    from django.contrib import messages
    
    session = get_object_or_404(InventorySession, id=session_id)
    
    # التحقق: لو مفيش أصول اتمسحت خالص
    if session.scanned_items.count() == 0:
        messages.warning(request, 'لم يتم جرد أي أصل بعد. يرجى مسح الأكواد أولاً.')
        return redirect('inventory_scan', session_id=session.id)

    # 1. جلب كل الأصول المتوقعة
    expected_assets = CategoryType.objects.all()
    if session.branch: expected_assets = expected_assets.filter(branch=session.branch)
    if session.location: expected_assets = expected_assets.filter(location=session.location)
        
    expected_codes = set(expected_assets.values_list('full_code', flat=True))
    
    # 2. جلب الأصول اللي اتمسحت
    scanned_items = session.scanned_items.all()
    scanned_codes = set(scanned_items.values_list('full_code', flat=True))
    
    # 3. الحسابات
    found_codes = expected_codes.intersection(scanned_codes)
    missing_codes = expected_codes - scanned_codes
    extra_codes = scanned_codes - expected_codes  # دي هتكون الأكواد الغريبة أو اللي برا المكان
    
    # 4. الترقيم والتابات
    active_tab = request.GET.get('tab', 'missing')
    
    if active_tab == 'found':
        display_data = expected_assets.filter(full_code__in=found_codes).order_by('full_code')
    elif active_tab == 'extra':
        # الأكواد الغريبة مش هتكون في جدول الأصول، فهنبعت الأكواد نفسها
        display_data = list(extra_codes) 
    else:
        display_data = expected_assets.filter(full_code__in=missing_codes).order_by('full_code')

    paginator = Paginator(display_data, 20)
    page_obj = paginator.get_page(request.GET.get('page'))
    
    context = {
        'session': session,
        'expected_count': len(expected_codes),
        'scanned_count': len(scanned_codes),
        'found_count': len(found_codes),
        'missing_count': len(missing_codes),
        'extra_count': len(extra_codes),
        'active_tab': active_tab,
        'page_obj': page_obj,
    }
    return render(request, 'inventory_detail.html', context)


@login_required
def inventory_scan(request, session_id):
    """شاشة مسح الـ QR للجرد"""
    session = get_object_or_404(InventorySession, id=session_id)
    
    if request.method == 'POST':
        scanned_code = request.POST.get('qr_code', '').strip()
        
        if not scanned_code:
            return JsonResponse({'status': 'error', 'message': 'لم يتم مسح أي كود.'})

        # 1. هل الكود موجود في السيستم؟
        asset = CategoryType.objects.filter(full_code=scanned_code).first()

        if not asset:
            # الكود مش موجود في السيستم (كود غريب)
            # بنسجله في الجلسة عشان يظهر في التقرير
            if not InventoryItem.objects.filter(session=session, full_code=scanned_code).exists():
                InventoryItem.objects.create(session=session, full_code=scanned_code)
            
            return JsonResponse({
                'status': 'error', 
                'message': 'كود غير متعارف عليه! تم تسجيله في قائمة الأصول الغريبة.'
            })

        # 2. التحقق من الفرع والموقع
        if session.branch_id and asset.branch_id != session.branch_id:
            return JsonResponse({'status': 'warning', 'message': f'هذا الأصل موجود في فرع ({asset.branch.name}) وليس في الفرع الذي تجرده!'})
        if session.location_id and asset.location_id != session.location_id:
            return JsonResponse({'status': 'warning', 'message': f'هذا الأصل موجود في موقع ({asset.location.name}) وليس في الموقع الذي تجرده!'})

        # 3. هل تم مسحه قبل كده؟
        if InventoryItem.objects.filter(session=session, full_code=scanned_code).exists():
            return JsonResponse({'status': 'warning', 'message': 'تم مسح هذا الأصل بالفعل في هذه الجلسة!'})

        # تسجيل الأصل العادي
        InventoryItem.objects.create(session=session, full_code=scanned_code)
        
        success_msg = f'تم تسجيل الأصل: {asset.name_ar}'
        if not session.branch_id:
            success_msg += f' (موجود في فرع: {asset.branch.name})'
            
        return JsonResponse({
            'status': 'success', 
            'message': success_msg,
            'asset_name': asset.name_ar,
            'branch_name': asset.branch.name,
            'location_name': asset.location.name
        })

        # GET: عرض الشاشة
    scanned_items = session.scanned_items.all().order_by('-scan_time')
    
    # تجهيز الداتا عشان نعرض اسم الأصل والفرع حتى بعد الـ Reload
    formatted_items = []
    for item in scanned_items:
        asset = CategoryType.objects.filter(full_code=item.full_code).first()
        formatted_items.append({
            'full_code': item.full_code,
            'scan_time': item.scan_time,
            'asset_name': asset.name_ar if asset else 'غير متعارف عليه',
            'branch_name': asset.branch.name if asset else '-',
        })

    return render(request, 'inventory_scan.html', {
        'session': session,
        'scanned_items': formatted_items, # بنبعت الداتا المنسقة
        'scanned_count': len(formatted_items)
    })


@login_required
@permission_required('assets.change_inventorysession', raise_exception=True)
def inventory_close(request, session_id):
    """إغلاق جلسة الجرد"""
    session = get_object_or_404(InventorySession, id=session_id)
    if request.method == 'POST':
        session.status = 'closed'
        session.end_date = timezone.now()
        session.save()
        messages.success(request, 'تم إغلاق جلسة الجرد بنجاح')
        return redirect('inventory_detail', session_id=session.id)
    return redirect('inventory_detail', session_id=session.id)

@login_required
def export_inventory_excel(request, session_id):
    """تصدير نتائج الجرد إلى إكسيل"""
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from django.http import HttpResponse
    
    session = get_object_or_404(InventorySession, id=session_id)
    tab = request.GET.get('tab', 'missing')
    
    # 1. جلب البيانات (نفس منطق الـ detail)
    expected_assets = CategoryType.objects.all()
    if session.branch: expected_assets = expected_assets.filter(branch=session.branch)
    if session.location: expected_assets = expected_assets.filter(location=session.location)
        
    expected_codes = set(expected_assets.values_list('full_code', flat=True))
    scanned_items = session.scanned_items.all()
    scanned_codes = set(scanned_items.values_list('full_code', flat=True))
    found_codes = expected_codes.intersection(scanned_codes)
    missing_codes = expected_codes - scanned_codes
    extra_codes = scanned_codes - expected_codes
    
    if tab == 'found':
        data = expected_assets.filter(full_code__in=found_codes)
        filename = "inventory_found.xlsx"
        title = "الأصول الموجودة"
    elif tab == 'extra':
        data = list(extra_codes) # دي ليستة نصوص
        filename = "inventory_extra.xlsx"
        title = "أكواد غير متعارف عليها"
    else:
        data = expected_assets.filter(full_code__in=missing_codes)
        filename = "inventory_missing.xlsx"
        title = "الأصول المفقودة"

    # 2. تجهيز ملف الإكسيل (الجزء اللي كان ناقص)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = title
    
    headers = ['الكود الكامل', 'اسم الأصل', 'الفرع', 'الموقع', 'الطابق', 'رقم الغرفة']
    ws.append(headers)
    
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid")
        ws.column_dimensions[cell.column_letter].width = 20

    # 3. تعبئة البيانات
    for asset in data:
        if tab == 'extra':
            # لو كود غريب (نص)
            ws.append([asset, 'غير متعارف عليه', '-', '-', '-', '-'])
        else:
            # لو أصل عادي
            ws.append([
                asset.full_code,
                asset.name_ar,
                asset.branch.name,
                asset.location.name if asset.location else '-',
                asset.floor.name if asset.floor else '-',
                asset.room_number if asset.room_number else '-'
            ])

    # 4. تصدير الملف
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename={filename}'
    wb.save(response)
    return response














import subprocess
from django.http import FileResponse
import os
from datetime import datetime
from django.conf import settings
from django.contrib.auth.decorators import login_required, user_passes_test

# دالة بتتأكد إن اللي داخل هو أدمن (عشان النسخ الاحتياطي حساس)
def is_admin(user):
    return user.is_superuser

import subprocess
from django.http import HttpResponse
from datetime import datetime
from django.conf import settings
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.shortcuts import redirect

@login_required
@user_passes_test(is_admin)
def backup_database(request):
    """توليد نسخة احتياطية من الداتابيز وتنزيلها مباشرة بدون تخزينها في media"""
    
    db_name = settings.DATABASES['default']['NAME']
    db_user = settings.DATABASES['default']['USER']
    db_password = settings.DATABASES['default']['PASSWORD']
    db_host = settings.DATABASES['default']['HOST']
    db_port = settings.DATABASES['default']['PORT']
    
    filename = f"backup_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.sql"
    
    try:
        # 1. تجهيز الأمر (بنستخدم list عشان نتفادى مشاكل الرموز في الباسورد)
        command = [
            'mysqldump',
            '-h', db_host,
            '-P', str(db_port),
            '-u', db_user,
            f'-p{db_password}', # مفيش مسافة بين -p والباسورد
            db_name
        ]
        
        # لو الباسورد فاضي، منضيفش الخيار
        if not db_password:
            command.remove(f'-p{db_password}')

        # 2. تنفيذ الأمر وتخزين الناتج في الذاكرة
        process = subprocess.run(command, capture_output=True, text=True)
        
        if process.returncode == 0:
            # 3. تجهيز الـ Response للتنزيل
            response = HttpResponse(process.stdout, content_type='application/sql')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
        else:
            messages.error(request, f'حدث خطأ في mysqldump: {process.stderr}')
            return redirect('dashboard')
            
    except FileNotFoundError:
        messages.error(request, 'أداة mysqldump غير موجودة! يرجى تثبيت MySQL أو إضافتها إلى PATH.')
        return redirect('dashboard')
    except Exception as e:
        messages.error(request, f'خطأ غير متوقع: {e}')
        return redirect('dashboard')

    




@login_required
def qr_print_labels(request):
    """صفحة طباعة ملصقات QR Code للأصول حسب الفرع أو مجموعة الأصل"""
    from apps.assets.services.qr_service import generate_qr_for_category_type

    selected_branch = request.GET.get('branch', '')
    category_filter = request.GET.get('category', '')
    efficiency_filter = request.GET.get('efficiency', '')

    branches = Branch.objects.exclude(code='00').order_by('code')

    qs = CategoryType.objects.select_related(
        'branch', 'category', 'category__main_asset',
        'location', 'floor', 'sector'
    )

    if selected_branch:
        qs = qs.filter(branch_id=selected_branch)
    if category_filter:
        qs = qs.filter(category_id=category_filter)
    if efficiency_filter:
        qs = qs.filter(efficiency=efficiency_filter)

    qs = qs.order_by('branch__code', 'category__code', 'id')

    assets_list = list(qs)
    for asset in assets_list:
        missing_file = False
        if asset.qr_code:
            rel = asset.qr_code.lstrip('/')
            if rel.startswith('media/'):
                rel = rel[len('media/'):]
            missing_file = not os.path.exists(os.path.join(settings.MEDIA_ROOT, rel))
        if not asset.qr_code or missing_file:
            qr_url = generate_qr_for_category_type(asset)
            CategoryType.objects.filter(pk=asset.pk).update(qr_code=qr_url)
            asset.qr_code = qr_url

    if selected_branch:
        category_ids = CategoryType.objects.filter(branch_id=selected_branch).values_list('category_id', flat=True).distinct()
    else:
        category_ids = CategoryType.objects.values_list('category_id', flat=True).distinct()

    categories = Category.objects.filter(id__in=category_ids).select_related('main_asset').order_by('main_asset__code', 'code')

    context = {
        'assets': assets_list,
        'branches': branches,
        'categories': categories,
        'selected_branch': selected_branch,
        'category_filter': category_filter,
        'efficiency_filter': efficiency_filter,
        'efficiency_choices': CategoryType.EFFICIENCY_CHOICES,
    }
    return render(request, 'qr_print_labels.html', context)