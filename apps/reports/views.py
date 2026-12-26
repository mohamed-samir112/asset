from django.shortcuts import render
from django.http import HttpResponse
from datetime import datetime
from django.core.paginator import Paginator
from apps.assets.models import CategoryType, MainAsset
from apps.reference.models import Branch
import openpyxl
from openpyxl.styles import Font, PatternFill
from openpyxl.drawing.image import Image as XLImage
from django.http import HttpResponse
from datetime import datetime
from apps.assets.models import CategoryType
from django.conf import settings
import os
from dateutil.relativedelta import relativedelta
from apps.assets.models import AssetMovement
from apps.reference.models import Location
from apps.assets.models import Vehicle
from django.contrib.auth.decorators import login_required


# ============================================================
# 1) صفحة كروت التقارير
# ============================================================
# صفحة القائمة
@login_required
def reports_menu(request):
    return render(request, 'reports/reports_menu.html')



# ============================================================
# 2) سجل الأصول
# ============================================================

@login_required
def report_asset_register(request):
    from django.core.paginator import Paginator
    from datetime import datetime
    from apps.assets.models import CategoryType, MainAsset
    from apps.reference.models import Branch
    
    # 1. استقبال كل الفلاتر
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')
    branch_filter = request.GET.get('branch', '')
    main_asset_filter = request.GET.get('main_asset', '') # <--- الفلتر بتاع فئة الأصل
    
    # 2. تواريخ افتراضية
    if not start_date_str:
        start_date_str = f"{datetime.now().year}-01-01"
    if not end_date_str:
        end_date_str = datetime.now().strftime('%Y-%m-%d')
        
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    # 3. الفلترة الأساسية
    assets = CategoryType.objects.filter(
        purchase_date__gte=start_date,
        purchase_date__lte=end_date
    ).select_related('branch', 'category', 'category__main_asset', 'location', 'floor')

    if branch_filter:
        assets = assets.filter(branch_id=branch_filter)
    if main_asset_filter:
        assets = assets.filter(category__main_asset_id=main_asset_filter)
        
    assets = assets.order_by('purchase_date')

    # 4. حساب الإهلاك
    for asset in assets:
        if asset.purchase_date and asset.category.main_asset.depreciation_years and asset.purchase_date <= end_date:
            # حساب الأيام اللي عدت من تاريخ الشراء لحد نهاية التقرير
            days_passed = (end_date - asset.purchase_date).days
            if days_passed < 0: days_passed = 0
            
            # الإهلاك اليومي
            daily_dep = float(asset.price) / (asset.category.main_asset.depreciation_years * 365)
            
            asset.calc_monthly_dep = asset.monthly_depreciation
            asset.calc_accumulated_dep = days_passed * daily_dep
            
            if asset.calc_accumulated_dep > float(asset.price):
                asset.calc_accumulated_dep = float(asset.price)
                
            asset.calc_book_value = float(asset.price) - asset.calc_accumulated_dep
        else:
            asset.calc_monthly_dep = asset.monthly_depreciation if asset.category.main_asset.depreciation_years else 0
            asset.calc_accumulated_dep = 0
            asset.calc_book_value = asset.price or 0
    # 5. الترقيم
    paginator = Paginator(assets, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # 6. جلب الفروع وفئات الأصول للفلاتر
    branches = Branch.objects.exclude(code='00').order_by('code')
    main_assets = MainAsset.objects.all().order_by('code')

    # 7. الـ Context (لازم يكون فيه كل المتغيرات اللي في الـ HTML)
    context = {
        'page_obj': page_obj,
        'branches': branches,
        'main_assets': main_assets,
        'start_date': start_date_str,
        'end_date': end_date_str,
        'branch_filter': branch_filter,
        'main_asset_filter': main_asset_filter, # <--- السطر المهم
    }
    return render(request, 'reports/asset_register.html', context)



# ============================================================
# تصدير سجل الأصول إلى إكسيل
# ============================================================

@login_required
def export_report_asset_register(request):
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')
    branch_filter = request.GET.get('branch', '')
    main_asset_filter = request.GET.get('main_asset', '')
    
    if not start_date_str: start_date_str = f"{datetime.now().year}-01-01"
    if not end_date_str: end_date_str = datetime.now().strftime('%Y-%m-%d')
        
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    assets = CategoryType.objects.filter(purchase_date__gte=start_date, purchase_date__lte=end_date).select_related('branch', 'category', 'category__main_asset', 'location', 'floor')
    if branch_filter: assets = assets.filter(branch_id=branch_filter)
    if main_asset_filter: assets = assets.filter(category__main_asset_id=main_asset_filter)
    assets = assets.order_by('purchase_date')

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "سجل الأصول"

    headers = ['QR Code', 'الباركود', 'فئة الأصل', 'مجموعة الأصل', 'اسم نوع الأصل', 'الفرع', 'رقم الغرفة', 'الطابق', 'تاريخ الشراء', 'القيمة عند الشراء', 'تاريخ انتهاء الضمان']
    
    month_headers = []
    current_date = start_date.replace(day=1)
    while current_date <= end_date:
        month_headers.append(current_date.strftime('%B %Y'))
        current_date += relativedelta(months=1)

    headers.extend(month_headers)
    headers.extend(['مجمع الإهلاك', 'صافي القيمة'])
    ws.append(headers)

    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid")
        ws.column_dimensions[cell.column_letter].width = 20
    ws.column_dimensions['A'].width = 15

    for row_idx, asset in enumerate(assets, start=2):
        warranty_str = asset.warranty_end_date.strftime('%Y-%m-%d') if asset.warranty_years > 0 and asset.warranty_end_date else "-"

        # حساب المجمع من تواريخ الفلتر
                # حساب مجمع الإهلاك للفترة (من - إلى) بالطريقة الجديدة
        total_acc_dep = 0
        if asset.purchase_date and asset.category.main_asset.depreciation_years and asset.purchase_date <= end_date:
            import calendar
            
            # المعادلة الأساسية
            annual_dep = float(asset.price) / asset.category.main_asset.depreciation_years
            monthly_dep = annual_dep / 12
            
            # إحنا هنحسب الفرق بين تاريخين (من وإلى)
            # لو الشراء قبل "من تاريخ"، نبدأ الحساب من "من تاريخ"
            calc_start = max(start_date, asset.purchase_date)
            
            # عدد الشهور الكاملة اللي عدت بين (بداية الحساب) و (نهاية التقرير)
            months_passed = (end_date.year - calc_start.year) * 12 + (end_date.month - calc_start.month)
            
            # لو النهاردة (نهاية التقرير) لسه مكملناش يوم الشراء في الشهر، منخصمش شهر
            if end_date.day < calc_start.day:
                months_passed -= 1
                
            if months_passed < 0: months_passed = 0
            
            # حساب الأيام المتبقية في الشهر الأخير (بتاع نهاية التقرير)
            days_in_end_month = calendar.monthrange(end_date.year, end_date.month)[1]
            daily_dep_end = monthly_dep / days_in_end_month
            remaining_days = end_date.day
            
            # المجمع = (الشهور الكاملة × الشهري) + (أيام الشهر الأخير × اليومي)
            total_acc_dep = (months_passed * monthly_dep) + (remaining_days * daily_dep_end)
            
            if total_acc_dep > float(asset.price): 
                total_acc_dep = float(asset.price)
        
        book_value = (float(asset.price) - total_acc_dep) if asset.price else 0

        row_data = [
            '', asset.full_code, asset.category.main_asset.name_ar, asset.category.name_ar, asset.name_ar,
            asset.branch.name, asset.room_number if asset.room_number else '-', asset.floor.name if asset.floor else '-',
            asset.purchase_date.strftime('%Y-%m-%d') if asset.purchase_date else '-', float(asset.price) if asset.price else 0, warranty_str
        ]

        month_data = []
        current_month_start = start_date.replace(day=1)
        while current_month_start <= end_date:
            if current_month_start < asset.purchase_date.replace(day=1):
                month_data.append("لم يتم الشراء بعد")
            else:
                if current_month_start.year == end_date.year and current_month_start.month == end_date.month:
                    days_in_month = (end_date - current_month_start).days + 1
                    daily_dep = float(asset.price) / (asset.category.main_asset.depreciation_years * 365)
                    dep_for_month = days_in_month * daily_dep
                else:
                    dep_for_month = asset.monthly_depreciation if asset.category.main_asset.depreciation_years else 0
                month_data.append(round(float(dep_for_month), 2))
            current_month_start += relativedelta(months=1)

        ws.append(row_data + month_data + [round(float(total_acc_dep), 2), round(float(book_value), 2) if book_value > 0 else "مستهلكة دفترياً"])

        if asset.qr_code:
            image_path = os.path.join(settings.MEDIA_ROOT, asset.qr_code.replace('/media/', ''))
            if os.path.exists(image_path):
                try:
                    img = XLImage(image_path); img.width = 60; img.height = 60
                    ws.add_image(img, f'A{row_idx}'); ws.row_dimensions[row_idx].height = 50
                except Exception: pass

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=asset_register_detailed.xlsx'
    wb.save(response)
    return response
# ======================================  التقرير رقم 2======================#
@login_required
def report_depreciation(request):
    from django.core.paginator import Paginator
    from datetime import datetime
    from apps.assets.models import CategoryType, MainAsset
    from apps.reference.models import Branch
    
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')
    branch_filter = request.GET.get('branch', '')
    main_asset_filter = request.GET.get('main_asset', '')
    
    if not start_date_str:
        start_date_str = f"{datetime.now().year}-01-01"
    if not end_date_str:
        end_date_str = datetime.now().strftime('%Y-%m-%d')
        
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    # التعديل: بنجيب الأصول اللي اتشرت في الفترة (من - إلى)
    assets = CategoryType.objects.filter(
        purchase_date__gte=start_date,
        purchase_date__lte=end_date
    ).select_related('branch', 'category', 'category__main_asset', 'location', 'floor')

    if branch_filter:
        assets = assets.filter(branch_id=branch_filter)
    if main_asset_filter:
        assets = assets.filter(category__main_asset_id=main_asset_filter)
        
    assets = assets.order_by('purchase_date')

    for asset in assets:
        if asset.purchase_date and asset.category.main_asset.depreciation_years and asset.purchase_date <= end_date:
            # حساب الأيام اللي عدت من تاريخ الشراء لحد نهاية التقرير
            days_passed = (end_date - asset.purchase_date).days
            if days_passed < 0: days_passed = 0
            
            # الإهلاك اليومي
            daily_dep = float(asset.price) / (asset.category.main_asset.depreciation_years * 365)
            
            asset.calc_monthly_dep = asset.monthly_depreciation
            asset.calc_accumulated_dep = days_passed * daily_dep
            
            if asset.calc_accumulated_dep > float(asset.price):
                asset.calc_accumulated_dep = float(asset.price)
                
            asset.calc_book_value = float(asset.price) - asset.calc_accumulated_dep
        else:
            asset.calc_monthly_dep = asset.monthly_depreciation if asset.category.main_asset.depreciation_years else 0
            asset.calc_accumulated_dep = 0
            asset.calc_book_value = asset.price or 0

    paginator = Paginator(assets, 20)
    page_obj = paginator.get_page(request.GET.get('page'))
    branches = Branch.objects.exclude(code='00').order_by('code')
    main_assets = MainAsset.objects.all().order_by('code')

    context = {
        'page_obj': page_obj, 'branches': branches, 'main_assets': main_assets,
        'start_date': start_date_str, 'end_date': end_date_str,
        'branch_filter': branch_filter, 'main_asset_filter': main_asset_filter,
    }
    return render(request, 'reports/depreciation.html', context)

# ====================================== تصدير التقرير رقم 2======================#
def export_report_depreciation(request):
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')
    branch_filter = request.GET.get('branch', '')
    main_asset_filter = request.GET.get('main_asset', '')
    
    if not start_date_str: start_date_str = f"{datetime.now().year}-01-01"
    if not end_date_str: end_date_str = datetime.now().strftime('%Y-%m-%d')
        
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    assets = CategoryType.objects.filter(purchase_date__gte=start_date, purchase_date__lte=end_date).select_related('branch', 'category', 'category__main_asset', 'location', 'floor')
    if branch_filter: assets = assets.filter(branch_id=branch_filter)
    if main_asset_filter: assets = assets.filter(category__main_asset_id=main_asset_filter)
    assets = assets.order_by('purchase_date')

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "تقرير الإهلاك"
    
    headers = ['QR Code', 'الباركود', 'فئة الأصل', 'مجموعة الأصل', 'اسم نوع الأصل', 'الفرع', 'رقم الغرفة', 'الطابق', 'تاريخ الشراء', 'القيمة عند الشراء', 'تاريخ انتهاء الضمان']
    
    month_headers = []
    current_date = start_date.replace(day=1)
    while current_date <= end_date:
        month_headers.append(current_date.strftime('%B %Y'))
        current_date += relativedelta(months=1)

    headers.extend(month_headers)
    headers.extend(['مجمع الإهلاك', 'صافي القيمة'])
    ws.append(headers)

    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid")
        ws.column_dimensions[cell.column_letter].width = 20
    ws.column_dimensions['A'].width = 15

    for row_idx, asset in enumerate(assets, start=2):
        warranty_str = asset.warranty_end_date.strftime('%Y-%m-%d') if asset.warranty_years > 0 and asset.warranty_end_date else "-"
        
                # حساب مجمع الإهلاك للفترة (من - إلى) بالطريقة الجديدة
        total_acc_dep = 0
        if asset.purchase_date and asset.category.main_asset.depreciation_years and asset.purchase_date <= end_date:
            import calendar
            
            # المعادلة الأساسية
            annual_dep = float(asset.price) / asset.category.main_asset.depreciation_years
            monthly_dep = annual_dep / 12
            
            # إحنا هنحسب الفرق بين تاريخين (من وإلى)
            # لو الشراء قبل "من تاريخ"، نبدأ الحساب من "من تاريخ"
            calc_start = max(start_date, asset.purchase_date)
            
            # عدد الشهور الكاملة اللي عدت بين (بداية الحساب) و (نهاية التقرير)
            months_passed = (end_date.year - calc_start.year) * 12 + (end_date.month - calc_start.month)
            
            # لو النهاردة (نهاية التقرير) لسه مكملناش يوم الشراء في الشهر، منخصمش شهر
            if end_date.day < calc_start.day:
                months_passed -= 1
                
            if months_passed < 0: months_passed = 0
            
            # حساب الأيام المتبقية في الشهر الأخير (بتاع نهاية التقرير)
            days_in_end_month = calendar.monthrange(end_date.year, end_date.month)[1]
            daily_dep_end = monthly_dep / days_in_end_month
            remaining_days = end_date.day
            
            # المجمع = (الشهور الكاملة × الشهري) + (أيام الشهر الأخير × اليومي)
            total_acc_dep = (months_passed * monthly_dep) + (remaining_days * daily_dep_end)
            
            if total_acc_dep > float(asset.price): 
                total_acc_dep = float(asset.price)
        
        book_value = (float(asset.price) - total_acc_dep) if asset.price else 0

        row_data = [
            '', asset.full_code, asset.category.main_asset.name_ar, asset.category.name_ar, asset.name_ar,
            asset.branch.name, asset.room_number if asset.room_number else '-', asset.floor.name if asset.floor else '-',
            asset.purchase_date.strftime('%Y-%m-%d') if asset.purchase_date else '-', float(asset.price) if asset.price else 0, warranty_str
        ]

        month_data = []
        current_month_start = start_date.replace(day=1)
        while current_month_start <= end_date:
            if current_month_start < asset.purchase_date.replace(day=1):
                month_data.append("لم يتم الشراء بعد")
            else:
                if current_month_start.year == end_date.year and current_month_start.month == end_date.month:
                    days_in_month = (end_date - current_month_start).days + 1
                    daily_dep = float(asset.price) / (asset.category.main_asset.depreciation_years * 365)
                    dep_for_month = days_in_month * daily_dep
                else:
                    dep_for_month = asset.monthly_depreciation if asset.category.main_asset.depreciation_years else 0
                month_data.append(round(float(dep_for_month), 2))
            current_month_start += relativedelta(months=1)

        ws.append(row_data + month_data + [round(float(total_acc_dep), 2), round(float(book_value), 2) if book_value > 0 else "مستهلكة دفترياً"])

        if asset.qr_code:
            image_path = os.path.join(settings.MEDIA_ROOT, asset.qr_code.replace('/media/', ''))
            if os.path.exists(image_path):
                try:
                    img = XLImage(image_path); img.width = 60; img.height = 60
                    ws.add_image(img, f'A{row_idx}'); ws.row_dimensions[row_idx].height = 50
                except Exception: pass

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=depreciation_report.xlsx'
    wb.save(response)
    return response
# ==========================التقرير التالت=================================#


@login_required
def report_additions(request):
    from django.core.paginator import Paginator
    from datetime import datetime
    from apps.assets.models import CategoryType, MainAsset
    from apps.reference.models import Branch
    
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')
    branch_filter = request.GET.get('branch', '')
    main_asset_filter = request.GET.get('main_asset', '')
    
    if not start_date_str:
        start_date_str = f"{datetime.now().year}-01-01"
    if not end_date_str:
        end_date_str = datetime.now().strftime('%Y-%m-%d')
        
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    # الفرق هنا: بنجيب الأصول اللي اتشرت في الفترة دي بس
    assets = CategoryType.objects.filter(
        purchase_date__gte=start_date,
        purchase_date__lte=end_date
    ).select_related('branch', 'category', 'category__main_asset', 'location', 'floor')

    if branch_filter:
        assets = assets.filter(branch_id=branch_filter)
    if main_asset_filter:
        assets = assets.filter(category__main_asset_id=main_asset_filter)
        
    assets = assets.order_by('purchase_date')

    for asset in assets:
        if asset.purchase_date and asset.category.main_asset.depreciation_years and asset.purchase_date <= end_date:
            # حساب الأيام اللي عدت من تاريخ الشراء لحد نهاية التقرير
            days_passed = (end_date - asset.purchase_date).days
            if days_passed < 0: days_passed = 0
            
            # الإهلاك اليومي
            daily_dep = float(asset.price) / (asset.category.main_asset.depreciation_years * 365)
            
            asset.calc_monthly_dep = asset.monthly_depreciation
            asset.calc_accumulated_dep = days_passed * daily_dep
            
            if asset.calc_accumulated_dep > float(asset.price):
                asset.calc_accumulated_dep = float(asset.price)
                
            asset.calc_book_value = float(asset.price) - asset.calc_accumulated_dep
        else:
            asset.calc_monthly_dep = asset.monthly_depreciation if asset.category.main_asset.depreciation_years else 0
            asset.calc_accumulated_dep = 0
            asset.calc_book_value = asset.price or 0

    paginator = Paginator(assets, 20)
    page_obj = paginator.get_page(request.GET.get('page'))
    branches = Branch.objects.exclude(code='00').order_by('code')
    main_assets = MainAsset.objects.all().order_by('code')

    context = {
        'page_obj': page_obj, 'branches': branches, 'main_assets': main_assets,
        'start_date': start_date_str, 'end_date': end_date_str, 
        'branch_filter': branch_filter, 'main_asset_filter': main_asset_filter,
    }
    return render(request, 'reports/additions.html', context)



# =========================دالة التصدير =================================#
@login_required
def export_report_additions(request):
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')
    branch_filter = request.GET.get('branch', '')
    main_asset_filter = request.GET.get('main_asset', '')
    
    if not start_date_str: start_date_str = f"{datetime.now().year}-01-01"
    if not end_date_str: end_date_str = datetime.now().strftime('%Y-%m-%d')
        
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    assets = CategoryType.objects.filter(purchase_date__gte=start_date, purchase_date__lte=end_date).select_related('branch', 'category', 'category__main_asset', 'location', 'floor')
    if branch_filter: assets = assets.filter(branch_id=branch_filter)
    if main_asset_filter: assets = assets.filter(category__main_asset_id=main_asset_filter)
    assets = assets.order_by('purchase_date')

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "إضافات الأصول"
    
    headers = ['QR Code', 'الباركود', 'فئة الأصل', 'مجموعة الأصل', 'اسم نوع الأصل', 'الفرع', 'رقم الغرفة', 'الطابق', 'تاريخ الشراء', 'القيمة عند الشراء', 'تاريخ انتهاء الضمان']
    
    month_headers = []
    current_date = start_date.replace(day=1)
    while current_date <= end_date:
        month_headers.append(current_date.strftime('%B %Y'))
        current_date += relativedelta(months=1)

    headers.extend(month_headers)
    headers.extend(['مجمع الإهلاك', 'صافي القيمة'])
    ws.append(headers)

    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid")
        ws.column_dimensions[cell.column_letter].width = 20
    ws.column_dimensions['A'].width = 15

    for row_idx, asset in enumerate(assets, start=2):
        warranty_str = asset.warranty_end_date.strftime('%Y-%m-%d') if asset.warranty_years > 0 and asset.warranty_end_date else "-"

                # حساب مجمع الإهلاك للفترة (من - إلى) بالطريقة الجديدة
        total_acc_dep = 0
        if asset.purchase_date and asset.category.main_asset.depreciation_years and asset.purchase_date <= end_date:
            import calendar
            
            # المعادلة الأساسية
            annual_dep = float(asset.price) / asset.category.main_asset.depreciation_years
            monthly_dep = annual_dep / 12
            
            # إحنا هنحسب الفرق بين تاريخين (من وإلى)
            # لو الشراء قبل "من تاريخ"، نبدأ الحساب من "من تاريخ"
            calc_start = max(start_date, asset.purchase_date)
            
            # عدد الشهور الكاملة اللي عدت بين (بداية الحساب) و (نهاية التقرير)
            months_passed = (end_date.year - calc_start.year) * 12 + (end_date.month - calc_start.month)
            
            # لو النهاردة (نهاية التقرير) لسه مكملناش يوم الشراء في الشهر، منخصمش شهر
            if end_date.day < calc_start.day:
                months_passed -= 1
                
            if months_passed < 0: months_passed = 0
            
            # حساب الأيام المتبقية في الشهر الأخير (بتاع نهاية التقرير)
            days_in_end_month = calendar.monthrange(end_date.year, end_date.month)[1]
            daily_dep_end = monthly_dep / days_in_end_month
            remaining_days = end_date.day
            
            # المجمع = (الشهور الكاملة × الشهري) + (أيام الشهر الأخير × اليومي)
            total_acc_dep = (months_passed * monthly_dep) + (remaining_days * daily_dep_end)
            
            if total_acc_dep > float(asset.price): 
                total_acc_dep = float(asset.price)
        
        book_value = (float(asset.price) - total_acc_dep) if asset.price else 0

        row_data = [
            '', asset.full_code, asset.category.main_asset.name_ar, asset.category.name_ar, asset.name_ar,
            asset.branch.name, asset.room_number if asset.room_number else '-', asset.floor.name if asset.floor else '-',
            asset.purchase_date.strftime('%Y-%m-%d') if asset.purchase_date else '-', float(asset.price) if asset.price else 0, warranty_str
        ]

        month_data = []
        current_month_start = start_date.replace(day=1)
        while current_month_start <= end_date:
            if current_month_start < asset.purchase_date.replace(day=1):
                month_data.append("لم يتم الشراء بعد")
            else:
                if current_month_start.year == end_date.year and current_month_start.month == end_date.month:
                    days_in_month = (end_date - current_month_start).days + 1
                    daily_dep = float(asset.price) / (asset.category.main_asset.depreciation_years * 365)
                    dep_for_month = days_in_month * daily_dep
                else:
                    dep_for_month = asset.monthly_depreciation if asset.category.main_asset.depreciation_years else 0
                month_data.append(round(float(dep_for_month), 2))
            current_month_start += relativedelta(months=1)

        ws.append(row_data + month_data + [round(float(total_acc_dep), 2), round(float(book_value), 2) if book_value > 0 else "مستهلكة دفترياً"])

        if asset.qr_code:
            image_path = os.path.join(settings.MEDIA_ROOT, asset.qr_code.replace('/media/', ''))
            if os.path.exists(image_path):
                try:
                    img = XLImage(image_path); img.width = 60; img.height = 60
                    ws.add_image(img, f'A{row_idx}'); ws.row_dimensions[row_idx].height = 50
                except Exception: pass

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=additions_report.xlsx'
    wb.save(response)
    return response
# =========================التقرير الرابع =================================#
@login_required
def report_disposals(request):
    from django.core.paginator import Paginator
    from datetime import datetime
    from apps.assets.models import CategoryType, MainAsset, AssetMovement
    from apps.reference.models import Branch
    
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')
    branch_filter = request.GET.get('branch', '')
    main_asset_filter = request.GET.get('main_asset', '')
    
    if not start_date_str:
        start_date_str = f"{datetime.now().year}-01-01"
    if not end_date_str:
        end_date_str = datetime.now().strftime('%Y-%m-%d')
        
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    # بنجيب الأصول المستبعدة
    assets = CategoryType.objects.filter(
        efficiency='excluded' 
    ).select_related('branch', 'category', 'category__main_asset', 'location', 'floor')

    if branch_filter:
        assets = assets.filter(branch_id=branch_filter)
    if main_asset_filter:
        assets = assets.filter(category__main_asset_id=main_asset_filter)

    # بنجيب تاريخ الاستبعاد من الحركات
    assets_list = []
    for asset in assets:
        dispose_move = AssetMovement.objects.filter(
            category_type=asset, 
            movement_type='dispose'
        ).order_by('-movement_date').first()
        
        if dispose_move:
            dispose_date = dispose_move.movement_date.date()
            # فلترة بالتاريخ
            if start_date <= dispose_date <= end_date:
                asset.dispose_date = dispose_date
                assets_list.append(asset)

    # ترتيب حسب تاريخ الاستبعاد
    assets_list.sort(key=lambda x: x.dispose_date, reverse=True)

    paginator = Paginator(assets_list, 20)
    page_obj = paginator.get_page(request.GET.get('page'))
    
    branches = Branch.objects.exclude(code='00').order_by('code')
    main_assets = MainAsset.objects.all().order_by('code')

    context = {
        'page_obj': page_obj, 'branches': branches, 'main_assets': main_assets,
        'start_date': start_date_str, 'end_date': end_date_str, 
        'branch_filter': branch_filter, 'main_asset_filter': main_asset_filter,
    }
    return render(request, 'reports/disposals.html', context)

# =========================دالة التصدير =================================#
@login_required
def export_report_disposals(request):
    start_date = datetime.strptime(request.GET.get('start_date', f"{datetime.now().year}-01-01"), '%Y-%m-%d').date()
    end_date = datetime.strptime(request.GET.get('end_date', datetime.now().strftime('%Y-%m-%d')), '%Y-%m-%d').date()
    branch_filter = request.GET.get('branch', '')
    main_asset_filter = request.GET.get('main_asset', '')

    assets = CategoryType.objects.filter(efficiency='excluded').select_related('branch', 'category', 'category__main_asset', 'location', 'floor')
    if branch_filter: assets = assets.filter(branch_id=branch_filter)
    if main_asset_filter: assets = assets.filter(category__main_asset_id=main_asset_filter)

    assets_list = []
    for asset in assets:
        dispose_move = AssetMovement.objects.filter(category_type=asset, movement_type='dispose').order_by('-movement_date').first()
        if dispose_move:
            dispose_date = dispose_move.movement_date.date()
            if start_date <= dispose_date <= end_date:
                asset.dispose_date = dispose_date
                assets_list.append(asset)
    assets_list.sort(key=lambda x: x.dispose_date, reverse=True)

    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "إستبعادات الأصول"
    
    headers = [
        'الباركود', 'فئة الأصل', 'اسم نوع الأصل', 'الفرع', 
        'رقم الغرفة', 'الطابق', 'تاريخ الشراء', 'تاريخ انتهاء الضمان', 'تاريخ الاستبعاد', 
        'القيمة عند الشراء', 'صافي القيمة الدفترية'
    ] 
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid"); ws.column_dimensions[cell.column_letter].width = 20

    for asset in assets_list:
        warranty_str = asset.warranty_end_date.strftime('%Y-%m-%d') if asset.warranty_years > 0 and asset.warranty_end_date else "-"
        
        # حساب المجمع لحد تاريخ الاستبعاد
                # حساب مجمع الإهلاك للفترة (من - إلى) بالطريقة الجديدة
        total_acc_dep = 0
        if asset.purchase_date and asset.category.main_asset.depreciation_years and asset.purchase_date <= end_date:
            import calendar
            
            # المعادلة الأساسية
            annual_dep = float(asset.price) / asset.category.main_asset.depreciation_years
            monthly_dep = annual_dep / 12
            
            # إحنا هنحسب الفرق بين تاريخين (من وإلى)
            # لو الشراء قبل "من تاريخ"، نبدأ الحساب من "من تاريخ"
            calc_start = max(start_date, asset.purchase_date)
            
            # عدد الشهور الكاملة اللي عدت بين (بداية الحساب) و (نهاية التقرير)
            months_passed = (end_date.year - calc_start.year) * 12 + (end_date.month - calc_start.month)
            
            # لو النهاردة (نهاية التقرير) لسه مكملناش يوم الشراء في الشهر، منخصمش شهر
            if end_date.day < calc_start.day:
                months_passed -= 1
                
            if months_passed < 0: months_passed = 0
            
            # حساب الأيام المتبقية في الشهر الأخير (بتاع نهاية التقرير)
            days_in_end_month = calendar.monthrange(end_date.year, end_date.month)[1]
            daily_dep_end = monthly_dep / days_in_end_month
            remaining_days = end_date.day
            
            # المجمع = (الشهور الكاملة × الشهري) + (أيام الشهر الأخير × اليومي)
            total_acc_dep = (months_passed * monthly_dep) + (remaining_days * daily_dep_end)
            
            if total_acc_dep > float(asset.price): 
                total_acc_dep = float(asset.price)
        
        book_value = (float(asset.price) - total_acc_dep) if asset.price else 0

        ws.append([
            asset.full_code,
            asset.category.main_asset.name_ar,
            asset.name_ar,
            asset.branch.name,
            asset.room_number if asset.room_number else '-',
            asset.floor.name if asset.floor else '-',
            asset.purchase_date.strftime('%Y-%m-%d') if asset.purchase_date else '-',
            warranty_str,
            asset.dispose_date.strftime('%Y-%m-%d'),
            float(asset.price) if asset.price else 0,
            round(float(book_value), 2) if book_value > 0 else "مستهلكة دفترياً"
        ])

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=disposals_report.xlsx'
    wb.save(response)
    return response

# =========================التقرير الخامس   =================================#


@login_required
def report_fully_depreciated(request):
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    branch_filter = request.GET.get('branch', '')
    main_asset_filter = request.GET.get('main_asset', '')
    
    if not start_date_str: start_date_str = f"{datetime.now().year}-01-01"
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    # بنجيب كل الأصول اللي مش مستبعدة
    assets = CategoryType.objects.exclude(efficiency='excluded').select_related('branch', 'category', 'category__main_asset', 'location', 'floor')
    
    if branch_filter: assets = assets.filter(branch_id=branch_filter)
    if main_asset_filter: assets = assets.filter(category__main_asset_id=main_asset_filter)

    assets_list = []
    for asset in assets:
        # حساب القيمة الدفترية لحد تاريخ النهاية
        if asset.purchase_date and asset.category.main_asset.depreciation_years and asset.purchase_date <= end_date:
            from datetime import date
            import calendar
            
            # 1. الإهلاك السنوي والشهري
            annual_dep = float(asset.price) / asset.category.main_asset.depreciation_years
            monthly_dep = annual_dep / 12
            
            # 2. الشهور الكاملة اللي عدت
            months_passed = (end_date.year - asset.purchase_date.year) * 12 + (end_date.month - asset.purchase_date.month)
            if end_date.day < asset.purchase_date.day: months_passed -= 1
            if months_passed < 0: months_passed = 0
            
            # 3. الأيام في الشهر الأخير
            days_in_end_month = calendar.monthrange(end_date.year, end_date.month)[1]
            daily_dep_end = monthly_dep / days_in_end_month
            remaining_days = end_date.day
            
            # 4. المجمع
            acc_dep = (months_passed * monthly_dep) + (remaining_days * daily_dep_end)
            if acc_dep > float(asset.price): acc_dep = float(asset.price)
            
            book_value = float(asset.price) - acc_dep
        else:
            # لو مفيش تاريخ شراء أو مفيش سنوات إهلاك
            acc_dep = 0
            book_value = asset.price or 0

        # الشرط: لو القيمة الدفترية صفر أو أقل، يبقى الأصل مستهلك
        if book_value <= 0:
            asset.calc_acc_dep = acc_dep
            asset.calc_book_value = book_value
            assets_list.append(asset)

    paginator = Paginator(assets_list, 20)
    page_obj = paginator.get_page(request.GET.get('page'))
    branches = Branch.objects.exclude(code='00').order_by('code')
    main_assets = MainAsset.objects.all().order_by('code')

    context = {
        'page_obj': page_obj, 'branches': branches, 'main_assets': main_assets,
        'start_date': start_date_str, 'end_date': end_date_str, 
        'branch_filter': branch_filter, 'main_asset_filter': main_asset_filter,
    }
    return render(request, 'reports/fully_depreciated.html', context)





@login_required
def export_report_fully_depreciated(request):
    start_date_str = request.GET.get('start_date', f"{datetime.now().year}-01-01")
    end_date_str = request.GET.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    branch_filter = request.GET.get('branch', '')
    main_asset_filter = request.GET.get('main_asset', '')
    
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    assets = CategoryType.objects.exclude(efficiency='excluded').select_related('branch', 'category', 'category__main_asset', 'location', 'floor')
    if branch_filter: assets = assets.filter(branch_id=branch_filter)
    if main_asset_filter: assets = assets.filter(category__main_asset_id=main_asset_filter)

    assets_list = []
    for asset in assets:
        if asset.purchase_date and asset.category.main_asset.depreciation_years:
            # حساب الإهلاك الكلي لحد نهاية الفترة
            import calendar
            annual_dep = float(asset.price) / asset.category.main_asset.depreciation_years
            monthly_dep = annual_dep / 12
            
            months_passed = (end_date.year - asset.purchase_date.year) * 12 + (end_date.month - asset.purchase_date.month)
            if end_date.day < asset.purchase_date.day: months_passed -= 1
            if months_passed < 0: months_passed = 0
            
            days_in_end_month = calendar.monthrange(end_date.year, end_date.month)[1]
            daily_dep_end = monthly_dep / days_in_end_month
            remaining_days = end_date.day
            
            acc_dep = (months_passed * monthly_dep) + (remaining_days * daily_dep_end)
            if acc_dep > float(asset.price): acc_dep = float(asset.price)
            
            book_value = float(asset.price) - acc_dep
        else:
            acc_dep = 0
            book_value = asset.price or 0
            
        if book_value <= 0:
            asset.calc_acc_dep = acc_dep
            assets_list.append(asset)

    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "أصول مستهلكة"
    
    headers = ['الباركود', 'فئة الأصل', 'اسم نوع الأصل', 'الفرع', 'رقم الغرفة', 'الطابق', 'تاريخ الشراء', 'تاريخ انتهاء الضمان', 'القيمة عند الشراء', 'مجمع الإهلاك', 'الحالة الفنية']
    
    month_headers = []
    current_date = start_date.replace(day=1)
    while current_date <= end_date:
        month_headers.append(current_date.strftime('%B %Y'))
        current_date += relativedelta(months=1)
    headers.extend(month_headers)

    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid"); ws.column_dimensions[cell.column_letter].width = 20

    for asset in assets_list:
        warranty_str = asset.warranty_end_date.strftime('%Y-%m-%d') if asset.warranty_years > 0 and asset.warranty_end_date else "-"
        
        row_data = [
            asset.full_code, asset.category.main_asset.name_ar, asset.name_ar,
            asset.branch.name, asset.room_number if asset.room_number else '-',
            asset.floor.name if asset.floor else '-', 
            asset.purchase_date.strftime('%Y-%m-%d') if asset.purchase_date else '-',
            warranty_str,
            float(asset.price) if asset.price else 0,
            round(float(asset.calc_acc_dep), 2) if asset.calc_acc_dep else 0,
            asset.get_efficiency_display()
        ]

        month_data = []
        current_month_start = start_date.replace(day=1)
        
        # متغير عشان نتابع الإهلاك المتراكم في الأعمدة
        running_total = 0 
        
        while current_month_start <= end_date:
            if current_month_start < asset.purchase_date.replace(day=1):
                month_data.append("لم يتم الشراء بعد")
            else:
                # لو الإهلاك المتراكم وصل لسعر الشراء، يبقى الشهور الجديدة صفر
                if running_total >= float(asset.price):
                    dep_for_month = 0
                else:
                    if current_month_start.year == end_date.year and current_month_start.month == end_date.month:
                        days_in_month = (end_date - current_month_start).days + 1
                        daily_dep = float(asset.price) / (asset.category.main_asset.depreciation_years * 365)
                        dep_for_month = days_in_month * daily_dep
                    else:
                        dep_for_month = asset.monthly_depreciation if asset.category.main_asset.depreciation_years else 0
                        
                    # بنتأكد إن القسط ده مش هيعدي سعر الشراء
                    if running_total + dep_for_month > float(asset.price):
                        dep_for_month = float(asset.price) - running_total
                        
                dep_for_month = round(float(dep_for_month), 2)
                month_data.append(dep_for_month)
                running_total += dep_for_month
                
            current_month_start += relativedelta(months=1)

        ws.append(row_data + month_data)

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=fully_depreciated_report.xlsx'
    wb.save(response)
    return response
# =========================     للتقرير  الساس =================================#
@login_required
def report_location_details(request):
    branch_filter = request.GET.get('branch', '')
    location_filter = request.GET.get('location', '')
    
    start_date_str = request.GET.get('start_date', f"{datetime.now().year}-01-01")
    end_date_str = request.GET.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    assets = CategoryType.objects.none()
    if branch_filter and location_filter:
        # التعديل هنا: ضفنا شرط الفلترة بالتواريخ
        assets = CategoryType.objects.filter(
            branch_id=branch_filter, 
            location_id=location_filter,
            purchase_date__gte=start_date, # من تاريخ
            purchase_date__lte=end_date    # إلى تاريخ
        ).select_related('branch', 'location', 'floor', 'category', 'category__main_asset')

    # حساب الإهلاك
    for asset in assets:
        if asset.purchase_date and asset.category.main_asset.depreciation_years and asset.purchase_date <= end_date:
            import calendar
            annual_dep = float(asset.price) / asset.category.main_asset.depreciation_years
            monthly_dep = annual_dep / 12
            
            months_passed = (end_date.year - asset.purchase_date.year) * 12 + (end_date.month - asset.purchase_date.month)
            if end_date.day < asset.purchase_date.day: months_passed -= 1
            if months_passed < 0: months_passed = 0
            
            days_in_end_month = calendar.monthrange(end_date.year, end_date.month)[1]
            daily_dep_end = monthly_dep / days_in_end_month
            remaining_days = end_date.day
            
            acc_dep = (months_passed * monthly_dep) + (remaining_days * daily_dep_end)
            if acc_dep > float(asset.price): acc_dep = float(asset.price)
            
            asset.calc_accumulated_dep = acc_dep
            asset.calc_book_value = float(asset.price) - acc_dep
        else:
            asset.calc_accumulated_dep = 0
            asset.calc_book_value = asset.price or 0

    grouped_assets = {}
    for asset in assets:
        cat_key = f"{asset.category.main_asset.name_ar} - {asset.category.name_ar}"
        if cat_key not in grouped_assets:
            grouped_assets[cat_key] = []
        grouped_assets[cat_key].append(asset)

    branches = Branch.objects.exclude(code='00').order_by('code')
    locations = Location.objects.all().order_by('code')

    context = {
        'grouped_assets': grouped_assets,
        'branches': branches,
        'locations': locations,
        'start_date': start_date_str,
        'end_date': end_date_str,
        'branch_filter': branch_filter,
        'location_filter': location_filter,
    }
    return render(request, 'reports/location_details.html', context)
# =========================   دالة التصدير  للتقرير  السادس =================================#
@login_required
def export_report_location_details(request):
    branch_filter = request.GET.get('branch', '')
    location_filter = request.GET.get('location', '')
    start_date_str = request.GET.get('start_date', f"{datetime.now().year}-01-01")
    end_date_str = request.GET.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    assets = CategoryType.objects.none()
    if branch_filter and location_filter:
        # التعديل هنا: ضفنا شرط الفلترة بالتواريخ
        assets = CategoryType.objects.filter(
            branch_id=branch_filter, 
            location_id=location_filter,
            purchase_date__gte=start_date,
            purchase_date__lte=end_date
        ).select_related('branch', 'location', 'floor', 'category', 'category__main_asset')

    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "تفاصيل الموقع"
    
    headers = ['فئة الأصل', 'مجموعة الأصل', 'الباركود', 'اسم نوع الأصل', 'الفرع', 'رقم الغرفة', 'الطابق', 'تاريخ الشراء', 'تاريخ انتهاء الضمان', 'القيمة عند الشراء']
    
    month_headers = []
    current_date = start_date.replace(day=1)
    while current_date <= end_date:
        month_headers.append(current_date.strftime('%B %Y'))
        current_date += relativedelta(months=1)
    headers.extend(month_headers)
    headers.extend(['مجمع الإهلاك', 'صافي القيمة'])

    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid"); ws.column_dimensions[cell.column_letter].width = 20

    for asset in assets:
        warranty_str = asset.warranty_end_date.strftime('%Y-%m-%d') if asset.warranty_years > 0 and asset.warranty_end_date else "-"
        
        # حساب مجمع الإهلاك من تواريخ الفلتر
        total_acc_dep = 0
        if asset.purchase_date and asset.category.main_asset.depreciation_years and asset.purchase_date <= end_date:
            import calendar
            annual_dep = float(asset.price) / asset.category.main_asset.depreciation_years
            monthly_dep = annual_dep / 12
            
            calc_start = max(start_date, asset.purchase_date)
            months_passed = (end_date.year - calc_start.year) * 12 + (end_date.month - calc_start.month)
            if end_date.day < calc_start.day: months_passed -= 1
            if months_passed < 0: months_passed = 0
            
            days_in_end_month = calendar.monthrange(end_date.year, end_date.month)[1]
            daily_dep_end = monthly_dep / days_in_end_month
            
            total_acc_dep = (months_passed * monthly_dep) + (end_date.day * daily_dep_end)
            if total_acc_dep > float(asset.price): total_acc_dep = float(asset.price)
        
        book_value = (float(asset.price) - total_acc_dep) if asset.price else 0

        row_data = [
            asset.category.main_asset.name_ar, asset.category.name_ar, asset.full_code, asset.name_ar,
            asset.branch.name, asset.room_number if asset.room_number else '-', asset.floor.name if asset.floor else '-',
            asset.purchase_date.strftime('%Y-%m-%d') if asset.purchase_date else '-', warranty_str, float(asset.price) if asset.price else 0
        ]

        month_data = []
        current_month_start = start_date.replace(day=1)
        while current_month_start <= end_date:
            if current_month_start < asset.purchase_date.replace(day=1):
                month_data.append("لم يتم الشراء بعد")
            else:
                if current_month_start.year == end_date.year and current_month_start.month == end_date.month:
                    days_in_month = (end_date - current_month_start).days + 1
                    daily_dep = float(asset.price) / (asset.category.main_asset.depreciation_years * 365)
                    dep_for_month = days_in_month * daily_dep
                else:
                    dep_for_month = asset.monthly_depreciation if asset.category.main_asset.depreciation_years else 0
                month_data.append(round(float(dep_for_month), 2))
            current_month_start += relativedelta(months=1)

        ws.append(row_data + month_data + [round(float(total_acc_dep), 2), round(float(book_value), 2) if book_value > 0 else "مستهلكة دفترياً"])

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=location_details_report.xlsx'
    wb.save(response)
    return response


# =========================      التقرير  السابع =================================#
@login_required
def report_type_locations(request):
    from django.core.paginator import Paginator
    from datetime import datetime
    from apps.assets.models import CategoryType, MainAsset, Category
    
    main_asset_filter = request.GET.get('main_asset', '')
    category_filter = request.GET.get('category', '')
    
    start_date_str = request.GET.get('start_date', f"{datetime.now().year}-01-01")
    end_date_str = request.GET.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    assets = CategoryType.objects.select_related('branch', 'location', 'floor', 'category', 'category__main_asset')
    if main_asset_filter: assets = assets.filter(category__main_asset_id=main_asset_filter)
    if category_filter: assets = assets.filter(category_id=category_filter)

        # حساب الإهلاك
    for asset in assets:
        if asset.purchase_date and asset.category.main_asset.depreciation_years and asset.purchase_date <= end_date:
            days_passed = (end_date - asset.purchase_date).days
            if days_passed < 0: days_passed = 0
            daily_dep = float(asset.price) / (asset.category.main_asset.depreciation_years * 365)
            asset.calc_accumulated_dep = days_passed * daily_dep
            if asset.calc_accumulated_dep > float(asset.price): asset.calc_accumulated_dep = float(asset.price)
            asset.calc_book_value = float(asset.price) - asset.calc_accumulated_dep
        else:
            asset.calc_accumulated_dep = 0
            asset.calc_book_value = asset.price or 0

    grouped_assets = {}
    for asset in assets:
        type_name = f"{asset.category.main_asset.name_ar} / {asset.category.name_ar} / {asset.name_ar}"
        if type_name not in grouped_assets:
            grouped_assets[type_name] = []
        grouped_assets[type_name].append(asset)

    main_assets = MainAsset.objects.all().order_by('code')
    categories = Category.objects.all().order_by('code')

    context = {
        'grouped_assets': grouped_assets,
        'main_assets': main_assets,
        'categories': categories,
        'start_date': start_date_str,
        'end_date': end_date_str,
        'main_asset_filter': main_asset_filter,
        'category_filter': category_filter,
    }
    return render(request, 'reports/type_locations.html', context)
# =========================   دالة التصدير  للتقرير  السابع =================================#
@login_required
def export_report_type_locations(request):
    main_asset_filter = request.GET.get('main_asset', '')
    category_filter = request.GET.get('category', '')
    start_date_str = request.GET.get('start_date', f"{datetime.now().year}-01-01")
    end_date_str = request.GET.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    assets = CategoryType.objects.select_related('branch', 'location', 'floor', 'category', 'category__main_asset')
    if main_asset_filter: assets = assets.filter(category__main_asset_id=main_asset_filter)
    if category_filter: assets = assets.filter(category_id=category_filter)

    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "أنواع الأصول وأماكنها"
    
    headers = ['الباركود', 'اسم نوع الأصل', 'الفرع', 'رقم الغرفة', 'الطابق', 'تاريخ الشراء', 'تاريخ انتهاء الضمان', 'القيمة عند الشراء']
    
    month_headers = []
    current_date = start_date.replace(day=1)
    while current_date <= end_date:
        month_headers.append(current_date.strftime('%B %Y'))
        current_date += relativedelta(months=1)
    headers.extend(month_headers)
    headers.extend(['مجمع الإهلاك', 'صافي القيمة', 'الحالة'])

    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid"); ws.column_dimensions[cell.column_letter].width = 20

    for asset in assets:
        warranty_str = asset.warranty_end_date.strftime('%Y-%m-%d') if asset.warranty_years > 0 and asset.warranty_end_date else "-"
        
                # حساب مجمع الإهلاك للفترة (من - إلى) بالطريقة الجديدة
        total_acc_dep = 0
        if asset.purchase_date and asset.category.main_asset.depreciation_years and asset.purchase_date <= end_date:
            import calendar
            
            # المعادلة الأساسية
            annual_dep = float(asset.price) / asset.category.main_asset.depreciation_years
            monthly_dep = annual_dep / 12
            
            # إحنا هنحسب الفرق بين تاريخين (من وإلى)
            # لو الشراء قبل "من تاريخ"، نبدأ الحساب من "من تاريخ"
            calc_start = max(start_date, asset.purchase_date)
            
            # عدد الشهور الكاملة اللي عدت بين (بداية الحساب) و (نهاية التقرير)
            months_passed = (end_date.year - calc_start.year) * 12 + (end_date.month - calc_start.month)
            
            # لو النهاردة (نهاية التقرير) لسه مكملناش يوم الشراء في الشهر، منخصمش شهر
            if end_date.day < calc_start.day:
                months_passed -= 1
                
            if months_passed < 0: months_passed = 0
            
            # حساب الأيام المتبقية في الشهر الأخير (بتاع نهاية التقرير)
            days_in_end_month = calendar.monthrange(end_date.year, end_date.month)[1]
            daily_dep_end = monthly_dep / days_in_end_month
            remaining_days = end_date.day
            
            # المجمع = (الشهور الكاملة × الشهري) + (أيام الشهر الأخير × اليومي)
            total_acc_dep = (months_passed * monthly_dep) + (remaining_days * daily_dep_end)
            
            if total_acc_dep > float(asset.price): 
                total_acc_dep = float(asset.price)
        
        book_value = (float(asset.price) - total_acc_dep) if asset.price else 0

        row_data = [
            asset.full_code, asset.name_ar, asset.branch.name, asset.room_number if asset.room_number else '-',
            asset.floor.name if asset.floor else '-', asset.purchase_date.strftime('%Y-%m-%d') if asset.purchase_date else '-',
            warranty_str, float(asset.price) if asset.price else 0
        ]

        month_data = []
        current_month_start = start_date.replace(day=1)
        while current_month_start <= end_date:
            if current_month_start < asset.purchase_date.replace(day=1):
                month_data.append("لم يتم الشراء بعد")
            else:
                if current_month_start.year == end_date.year and current_month_start.month == end_date.month:
                    days_in_month = (end_date - current_month_start).days + 1
                    daily_dep = float(asset.price) / (asset.category.main_asset.depreciation_years * 365)
                    dep_for_month = days_in_month * daily_dep
                else:
                    dep_for_month = asset.monthly_depreciation if asset.category.main_asset.depreciation_years else 0
                month_data.append(round(float(dep_for_month), 2))
            current_month_start += relativedelta(months=1)

        ws.append(row_data + month_data + [round(float(total_acc_dep), 2), round(float(book_value), 2) if book_value > 0 else "مستهلكة دفترياً", asset.get_efficiency_display()])

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=type_locations_report.xlsx'
    wb.save(response)
    return response

# ============================================================
# تقارير السيارات
# ============================================================
@login_required
def report_vehicles_register(request):
    branch_filter = request.GET.get('branch', '')
    insured_filter = request.GET.get('insured', '')
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')
    
    if not start_date_str: start_date_str = f"{datetime.now().year}-01-01"
    if not end_date_str: end_date_str = datetime.now().strftime('%Y-%m-%d')
        
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    vehicles = Vehicle.objects.select_related('branch', 'category', 'location')
    vehicles = vehicles.filter(purchase_date__gte=start_date, purchase_date__lte=end_date)
    
    if branch_filter: vehicles = vehicles.filter(branch_id=branch_filter)
    if insured_filter == 'yes': vehicles = vehicles.filter(is_insured=True)
    elif insured_filter == 'no': vehicles = vehicles.filter(is_insured=False)
        
    vehicles = vehicles.order_by('-created_at')

    # حساب الإهلاك
    for v in vehicles:
        if v.purchase_date and v.category.main_asset.depreciation_years and v.purchase_date <= end_date:
            import calendar
            annual_dep = float(v.price) / v.category.main_asset.depreciation_years
            monthly_dep = annual_dep / 12
            
            months_passed = (end_date.year - v.purchase_date.year) * 12 + (end_date.month - v.purchase_date.month)
            if end_date.day < v.purchase_date.day: months_passed -= 1
            if months_passed < 0: months_passed = 0
            
            days_in_end_month = calendar.monthrange(end_date.year, end_date.month)[1]
            daily_dep_end = monthly_dep / days_in_end_month
            
            v.calc_monthly_dep = monthly_dep
            v.calc_accumulated_dep = (months_passed * monthly_dep) + (end_date.day * daily_dep_end)
            if v.calc_accumulated_dep > float(v.price): v.calc_accumulated_dep = float(v.price)
            v.calc_book_value = float(v.price) - v.calc_accumulated_dep
        else:
            v.calc_monthly_dep = 0
            v.calc_accumulated_dep = 0
            v.calc_book_value = v.price or 0

    paginator = Paginator(vehicles, 20)
    page_obj = paginator.get_page(request.GET.get('page'))
    branches = Branch.objects.exclude(code='00').order_by('code')

    context = {
        'page_obj': page_obj, 'branches': branches, 'branch_filter': branch_filter, 
        'insured_filter': insured_filter, 'start_date': start_date_str, 'end_date': end_date_str,
    }
    return render(request, 'reports/vehicles_register.html', context)






@login_required
def export_report_vehicles_register(request):
    branch_filter = request.GET.get('branch', '')
    insured_filter = request.GET.get('insured', '')
    start_date_str = request.GET.get('start_date', f"{datetime.now().year}-01-01")
    end_date_str = request.GET.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    vehicles = Vehicle.objects.select_related('branch', 'category', 'location')
    vehicles = vehicles.filter(purchase_date__gte=start_date, purchase_date__lte=end_date)
    if branch_filter: vehicles = vehicles.filter(branch_id=branch_filter)
    if insured_filter == 'yes': vehicles = vehicles.filter(is_insured=True)
    elif insured_filter == 'no': vehicles = vehicles.filter(is_insured=False)
    vehicles = vehicles.order_by('-created_at')

    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "سجل السيارات"
    
    # التعديل: ضفنا الأعمدة الجديدة في العناوين
    headers = ['الباركود', 'كود السيارة', 'اسم السيارة', 'الفرع', 'رقم اللوحة', 'رقم الموتور', 'رقم الشاسيه', 'التأمين', 'تاريخ الشراء', 'السعر', 'القسط الشهري', 'مجمع الإهلاك', 'صافي القيمة', 'الحالة']
    
    # إضافة أعمدة الشهور
    month_headers = []
    current_date = start_date.replace(day=1)
    while current_date <= end_date:
        month_headers.append(current_date.strftime('%B %Y'))
        current_date += relativedelta(months=1)
    headers.extend(month_headers)

    ws.append(headers)
    
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid"); ws.column_dimensions[cell.column_letter].width = 20
    ws.column_dimensions['A'].width = 15

    for v in vehicles:
        # حساب الإهلاك
        total_acc_dep = 0
        monthly_dep = 0
        if v.purchase_date and v.category.main_asset.depreciation_years and v.purchase_date <= end_date:
            import calendar
            annual_dep = float(v.price) / v.category.main_asset.depreciation_years
            monthly_dep = annual_dep / 12
            
            months_passed = (end_date.year - v.purchase_date.year) * 12 + (end_date.month - v.purchase_date.month)
            if end_date.day < v.purchase_date.day: months_passed -= 1
            if months_passed < 0: months_passed = 0
            
            days_in_end_month = calendar.monthrange(end_date.year, end_date.month)[1]
            daily_dep_end = monthly_dep / days_in_end_month
            
            total_acc_dep = (months_passed * monthly_dep) + (end_date.day * daily_dep_end)
            if total_acc_dep > float(v.price): total_acc_dep = float(v.price)
        
        book_value = (float(v.price) - total_acc_dep) if v.price else 0

        row_data = [
            v.barcode, v.manual_code, v.name, v.branch.name, v.plate_number, v.motor_number, v.chassis_number,
            'نعم' if v.is_insured else 'لا', v.purchase_date.strftime('%Y-%m-%d') if v.purchase_date else '-',
            float(v.price) if v.price else 0, round(monthly_dep, 2), round(total_acc_dep, 2), round(book_value, 2) if book_value > 0 else "مستهلكة دفترياً",
            v.get_efficiency_display()
        ]

        # حساب الشهور
        month_data = []
        current_month_start = start_date.replace(day=1)
        while current_month_start <= end_date:
            if current_month_start < v.purchase_date.replace(day=1):
                month_data.append("لم يتم الشراء بعد")
            else:
                if current_month_start.year == end_date.year and current_month_start.month == end_date.month:
                    days_in_month = (end_date - current_month_start).days + 1
                    daily_dep = float(v.price) / (v.category.main_asset.depreciation_years * 365)
                    dep_for_month = days_in_month * daily_dep
                else:
                    dep_for_month = v.monthly_depreciation if v.category.main_asset.depreciation_years else 0
                month_data.append(round(float(dep_for_month), 2))
            current_month_start += relativedelta(months=1)

        ws.append(row_data + month_data)

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=vehicles_register_detailed.xlsx'
    wb.save(response)
    return response


@login_required
def report_vehicles_depreciation(request):
    from django.core.paginator import Paginator
    from datetime import datetime
    from apps.assets.models import Vehicle
    from apps.reference.models import Branch
    
    branch_filter = request.GET.get('branch', '')
    start_date_str = request.GET.get('start_date', f"{datetime.now().year}-01-01")
    end_date_str = request.GET.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    vehicles = Vehicle.objects.select_related('branch', 'category')
    if branch_filter: vehicles = vehicles.filter(branch_id=branch_filter)
    
        # حساب الإهلاك
        # حساب الإهلاك
    for v in vehicles:
        if v.purchase_date and v.category.main_asset.depreciation_years and v.purchase_date <= end_date:
            days_passed = (end_date - v.purchase_date).days
            if days_passed < 0: days_passed = 0
            daily_dep = float(v.price) / (v.category.main_asset.depreciation_years * 365)
            v.calc_accumulated_dep = days_passed * daily_dep
            if v.calc_accumulated_dep > float(v.price): v.calc_accumulated_dep = float(v.price)
            v.calc_book_value = float(v.price) - v.calc_accumulated_dep
        else:
            v.calc_accumulated_dep = 0
            v.calc_book_value = v.price or 0

    paginator = Paginator(vehicles, 20)
    page_obj = paginator.get_page(request.GET.get('page'))
    branches = Branch.objects.exclude(code='00').order_by('code')

    context = {
        'page_obj': page_obj, 'branches': branches,
        'branch_filter': branch_filter, 
        'start_date': start_date_str, 
        'end_date': end_date_str,
    }
    return render(request, 'reports/vehicles_depreciation.html', context)





@login_required
def export_report_vehicles_depreciation(request):
    branch_filter = request.GET.get('branch', '')
    start_date_str = request.GET.get('start_date', f"{datetime.now().year}-01-01")
    end_date_str = request.GET.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

    vehicles = Vehicle.objects.select_related('branch', 'category')
    if branch_filter: vehicles = vehicles.filter(branch_id=branch_filter)

    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "إهلاك السيارات"
    
    # العناوين بدون أي شهور
    headers = ['الباركود', 'كود السيارة', 'اسم السيارة', 'الفرع', 'تاريخ الشراء', 'السعر', 'القسط الشهري', 'مجمع الإهلاك', 'صافي القيمة']

    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid")
        ws.column_dimensions[cell.column_letter].width = 20

    for v in vehicles:
        total_acc_dep = 0
        monthly_dep = 0
        
        # حساب الإهلاك بناءً على الفلتر
        if v.purchase_date and v.category.main_asset.depreciation_years and v.purchase_date <= end_date:
            annual_dep = float(v.price) / v.category.main_asset.depreciation_years
            monthly_dep = annual_dep / 12
            
            # بنحسب الأيام بين تاريخ (من) وتاريخ (إلى)
            calc_start = max(start_date, v.purchase_date)
            months_passed = (end_date.year - calc_start.year) * 12 + (end_date.month - calc_start.month)
            
            if end_date.day < calc_start.day: 
                months_passed -= 1
            if months_passed < 0: 
                months_passed = 0
            
            # الأيام في الشهر الأخير
            import calendar
            days_in_end_month = calendar.monthrange(end_date.year, end_date.month)[1]
            daily_dep_end = monthly_dep / days_in_end_month
            
            # المجمع = شهور كاملة + أيام الشهر الأخير
            total_acc_dep = (months_passed * monthly_dep) + (end_date.day * daily_dep_end)
            
            if total_acc_dep > float(v.price): 
                total_acc_dep = float(v.price)

        book_value = (float(v.price) - total_acc_dep) if v.price else 0

        # إضافة صف واحد فقط لكل سيارة
        ws.append([
            v.barcode, 
            v.manual_code, 
            v.name, 
            v.branch.name, 
            v.purchase_date.strftime('%Y-%m-%d') if v.purchase_date else '-',
            float(v.price) if v.price else 0,
            round(monthly_dep, 2),
            round(total_acc_dep, 2),
            round(float(book_value), 2) if book_value > 0 else "مستهلكة دفترياً"
        ])

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=vehicles_depreciation.xlsx'
    wb.save(response)
    return response