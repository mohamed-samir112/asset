import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from .models import (
    AssetPossession,
    AssetAcquisitionRequest,
    AssetTransfer,
    AssetDisposal,
    generate_serial,
)
from apps.reference.models import Branch, Location, SectorItem, Floor, SectorGroup, BusinessLine
from apps.assets.models import CategoryType


@login_required
def forms_menu(request):
    """صفحة الكروت الأربعة"""
    return render(request, 'forms/forms_menu.html')


# ==========================================
# 1. نموذج حيازة أصول (عرض - إضافة - طباعة)
# ==========================================

POSSESSION_FIELDS = [
    'asset_serial', 'asset_description', 'barcode', 'supplier_name',
    'invoice_number', 'invoice_date', 'cost_numbers', 'cost_words',
    'department', 'user_name', 'user_title', 'asset_receipt_by_user',
    'receipt_date', 'purchase_request_no', 'account_category',
    'account_number', 'room_number', 'expected_life',
    'dep_start_date', 'supplier_account_no', 'full_dep_date',
]


def _save_possession_data(request, obj):
    posted_serial = (request.POST.get('serial_number') or '').strip()
    if posted_serial:
        obj.serial_number = posted_serial
    elif not obj.pk:
        obj.serial_number = ''

    for field in POSSESSION_FIELDS:
        setattr(obj, field, request.POST.get(field, ''))

    obj.save()


@login_required
def possession_list(request):
    """عرض قائمة نماذج الحيازة مع البحث"""
    query = request.GET.get('q', '')
    possessions = AssetPossession.objects.all().order_by('-created_at')

    if query:
        possessions = possessions.filter(
            Q(serial_number__icontains=query) |
            Q(asset_serial__icontains=query) |
            Q(asset_description__icontains=query) |
            Q(department__icontains=query)
        )

    return render(request, 'forms/possession_list.html', {
        'possessions': possessions,
        'query': query
    })


@login_required
def possession_form(request):
    """إضافة أو تعديل نموذج حيازة (تحرير مباشر)"""
    pk = request.GET.get('pk')
    obj = get_object_or_404(AssetPossession, pk=pk) if pk else None
    next_serial = obj.serial_number if obj else generate_serial(AssetPossession)

    if request.method == 'POST':
        if obj is None:
            obj = AssetPossession()
        _save_possession_data(request, obj)
        messages.success(request, f'تم حفظ النموذج بنجاح! الرقم المسلسل: {obj.serial_number}')
        return redirect('possession_list')

    return render(request, 'forms/possession_form.html', {
        'obj': obj,
        'next_serial': next_serial,
    })


@login_required
def possession_print(request, pk):
    """عرض النموذج للطباعة (PDF)"""
    obj = get_object_or_404(AssetPossession, pk=pk)
    return render(request, 'forms/possession_print.html', {'obj': obj})


@login_required
def delete_possession(request, pk):
    """حذف نموذج حيازة"""
    if request.method == 'POST':
        obj = AssetPossession.objects.filter(pk=pk).first()
        if obj:
            obj.delete()
            messages.success(request, 'تم حذف النموذج بنجاح.')
        else:
            messages.warning(request, 'النموذج غير موجود أو تم حذفه بالفعل.')
    return redirect('possession_list')


@login_required
def edit_possession(request, pk):
    """تعديل نموذج حيازة موجود"""
    obj = get_object_or_404(AssetPossession, pk=pk)
    next_serial = obj.serial_number or generate_serial(AssetPossession)

    if request.method == 'POST':
        _save_possession_data(request, obj)
        return redirect('possession_print', pk=obj.pk)

    return render(request, 'forms/possession_form.html', {
        'obj': obj,
        'next_serial': next_serial,
    })


# ==========================================
# 2. نموذج طلب شراء أصول
# ==========================================

ACQUISITION_SIG_FIELDS = [
    'requester_sig_name', 'requester_sig_sign', 'requester_sig_date',
    'dept_mgr_sig_name', 'dept_mgr_sig_sign', 'dept_mgr_sig_date',
    'fin_ctrl_sig_name', 'fin_ctrl_sig_sign', 'fin_ctrl_sig_date',
    'fin_mgr_sig_name', 'fin_mgr_sig_sign', 'fin_mgr_sig_date',
]


def _save_acquisition_data(request, obj):
    obj.request_date = request.POST.get('request_date', '')
    obj.requester_name = request.POST.get('requester_name', '')
    obj.department = request.POST.get('department', '')
    obj.items_data = request.POST.get('items_data', '[]')
    obj.total_amount = request.POST.get('total_amount', '')
    obj.total_value_words = request.POST.get('total_value_words', '')
    obj.purchase_reason = request.POST.get('purchase_reason', '')

    for field in ACQUISITION_SIG_FIELDS:
        setattr(obj, field, request.POST.get(field, ''))

    obj.save()


@login_required
def acquisition_request(request):
    """إضافة طلب شراء جديد"""
    next_serial = generate_serial(AssetAcquisitionRequest)
    if request.method == 'POST':
        obj = AssetAcquisitionRequest()
        _save_acquisition_data(request, obj)
        messages.success(request, 'تم حفظ طلب الشراء بنجاح!')
        return redirect('acquisition_print', pk=obj.pk)

    empty_rows = list(range(1, 13))
    return render(request, 'forms/acquisition_form.html', {
        'empty_rows': empty_rows,
        'parsed_items': [],
        'next_serial': next_serial,
    })


@login_required
def acquisition_edit(request, pk):
    """تعديل طلب شراء موجود"""
    obj = get_object_or_404(AssetAcquisitionRequest, pk=pk)
    if request.method == 'POST':
        _save_acquisition_data(request, obj)
        messages.success(request, 'تم تحديث طلب الشراء بنجاح!')
        return redirect('acquisition_print', pk=obj.pk)

    try:
        parsed_items = json.loads(obj.items_data or '[]')
    except ValueError:
        parsed_items = []

    return render(request, 'forms/acquisition_form.html', {
        'obj': obj,
        'empty_rows': list(range(1, 13)),
        'parsed_items': parsed_items,
        'next_serial': obj.serial_number,
    })


@login_required
def acquisition_print(request, pk):
    """عرض وطباعة نموذج طلب الشراء"""
    obj = get_object_or_404(AssetAcquisitionRequest, pk=pk)
    try:
        parsed_items = json.loads(obj.items_data or '[]')
    except ValueError:
        parsed_items = []

    # تجهيز 12 صف دائماً للطباعة حتى لو بعض الصفوف فاضية
    rows = []
    for idx in range(1, 13):
        item = parsed_items[idx - 1] if idx - 1 < len(parsed_items) else {}
        rows.append({
            'index': idx,
            'description': item.get('description', ''),
            'qty': item.get('qty', ''),
            'unit_price': item.get('unit_price', ''),
            'total_price': item.get('total_price', ''),
        })

    return render(request, 'forms/acquisition_print.html', {
        'obj': obj,
        'rows': rows,
    })


@login_required
def acquisition_list(request):
    query = request.GET.get('q', '')
    requests = AssetAcquisitionRequest.objects.all().order_by('-created_at')

    if query:
        requests = requests.filter(
            Q(serial_number__icontains=query) |
            Q(requester_name__icontains=query) |
            Q(department__icontains=query)
        )
    return render(request, 'forms/acquisition_list.html', {'requests': requests, 'query': query})


@login_required
def acquisition_delete(request, pk):
    obj = get_object_or_404(AssetAcquisitionRequest, pk=pk)
    if request.method == 'POST':
        obj.delete()
    return redirect('acquisition_list')


# ==========================================
# 3. نقل حيازة (عرض - إضافة - بحث - حذف - تعديل - طباعة)
# ==========================================

TRANSFER_FIELDS = [
    'asset_serial', 'asset_description', 'barcode', 'room_number',
    'book_value', 'book_value_words',
    'new_department', 'new_user_name', 'new_user_title', 'new_room',
    'new_user_signature', 'receipt_date', 'asset_status',
    'old_department', 'old_user_name', 'old_user_title',
    'old_user_signature', 'handover_date',
    'possession_form_no', 'account_category', 'account_number',
    'prep_name', 'prep_title', 'prep_sign', 'prep_date',
    'appr_name', 'appr_title', 'appr_sign', 'appr_date',
]


def _save_transfer_data(request, obj):
    posted_serial = (request.POST.get('serial_number') or '').strip()
    if posted_serial:
        obj.serial_number = posted_serial
    elif not obj.pk:
        obj.serial_number = ''

    for field in TRANSFER_FIELDS:
        setattr(obj, field, request.POST.get(field, ''))
    obj.save()


@login_required
def transfer_form(request):
    """إضافة أو تعديل نموذج نقل حيازة"""
    pk = request.GET.get('pk')
    obj = get_object_or_404(AssetTransfer, pk=pk) if pk else None
    next_serial = obj.serial_number if obj else generate_serial(AssetTransfer)

    if request.method == 'POST':
        if obj is None:
            obj = AssetTransfer()
        _save_transfer_data(request, obj)
        messages.success(request, 'تم حفظ نموذج نقل الحيازة بنجاح!')
        return redirect('transfer_list')

    return render(request, 'forms/transfer_form.html', {
        'obj': obj,
        'next_serial': next_serial,
    })


@login_required
def transfer_edit(request, pk):
    """تعديل نموذج نقل حيازة موجود"""
    obj = get_object_or_404(AssetTransfer, pk=pk)
    if request.method == 'POST':
        _save_transfer_data(request, obj)
        messages.success(request, 'تم تحديث نموذج نقل الحيازة بنجاح!')
        return redirect('transfer_print', pk=obj.pk)

    return render(request, 'forms/transfer_form.html', {
        'obj': obj,
        'next_serial': obj.serial_number,
    })


@login_required
def transfer_print(request, pk):
    """عرض وطباعة نموذج نقل الحيازة"""
    obj = get_object_or_404(AssetTransfer, pk=pk)
    return render(request, 'forms/transfer_print.html', {'obj': obj})


@login_required
def transfer_delete(request, pk):
    """حذف نموذج نقل حيازة بأمان"""
    if request.method == 'POST':
        obj = AssetTransfer.objects.filter(pk=pk).first()
        if obj:
            obj.delete()
            messages.success(request, 'تم حذف نموذج نقل الحيازة بنجاح.')
        else:
            messages.warning(request, 'النموذج غير موجود أو تم حذفه بالفعل.')
    return redirect('transfer_list')


@login_required
def transfer_list(request):
    query = request.GET.get('q', '')
    transfers = AssetTransfer.objects.all().order_by('-created_at')
    if query:
        transfers = transfers.filter(
            Q(serial_number__icontains=query) |
            Q(asset_serial__icontains=query) |
            Q(asset_description__icontains=query)
        )
    return render(request, 'forms/transfer_list.html', {'transfers': transfers, 'query': query})


# ==========================================
# 4. استبعاد (عرض - إضافة - بحث - حذف - تعديل - طباعة)
# ==========================================

DISPOSAL_FIELDS = [
    'asset_serial', 'asset_description', 'barcode',
    'disposal_value', 'disposal_value_words',
    'acc_dep_value', 'acc_dep_words',
    'department', 'user_name', 'user_title', 'user_signature',
    'receipt_date', 'asset_condition',
    'disposal_reason', 'purchase_date', 'usage_start_date',
    'condition_at_purchase', 'sale_value', 'sale_value_words',
    'profit_loss', 'profit_loss_words',
    'possession_form_no', 'account_category', 'account_number',
    'prep_sign', 'prep_date', 'fin_mgr_sign', 'fin_mgr_date',
    'sector_head_sign', 'sector_head_date', 'ceo_sign', 'ceo_date',
    'asset_receipt_by_user',
]


def _save_disposal_data(request, obj):
    posted_serial = (request.POST.get('serial_number') or '').strip()
    if posted_serial:
        obj.serial_number = posted_serial
    elif not obj.pk:
        obj.serial_number = ''

    for field in DISPOSAL_FIELDS:
        setattr(obj, field, request.POST.get(field, ''))
    obj.save()


@login_required
def disposal_form(request):
    """إضافة أو تعديل نموذج استبعاد"""
    pk = request.GET.get('pk')
    obj = get_object_or_404(AssetDisposal, pk=pk) if pk else None
    next_serial = obj.serial_number if obj else generate_serial(AssetDisposal)

    if request.method == 'POST':
        if obj is None:
            obj = AssetDisposal()
        _save_disposal_data(request, obj)
        messages.success(request, 'تم حفظ نموذج الاستبعاد بنجاح!')
        return redirect('disposal_list')

    return render(request, 'forms/disposal_form.html', {
        'obj': obj,
        'next_serial': next_serial,
    })


@login_required
def disposal_edit(request, pk):
    """تعديل نموذج استبعاد موجود"""
    obj = get_object_or_404(AssetDisposal, pk=pk)
    if request.method == 'POST':
        _save_disposal_data(request, obj)
        messages.success(request, 'تم تحديث نموذج الاستبعاد بنجاح!')
        return redirect('disposal_print', pk=obj.pk)

    return render(request, 'forms/disposal_form.html', {
        'obj': obj,
        'next_serial': obj.serial_number,
    })


@login_required
def disposal_print(request, pk):
    """عرض وطباعة نموذج الاستبعاد"""
    obj = get_object_or_404(AssetDisposal, pk=pk)
    return render(request, 'forms/disposal_print.html', {'obj': obj})


@login_required
def disposal_delete(request, pk):
    """حذف نموذج استبعاد بأمان"""
    if request.method == 'POST':
        obj = AssetDisposal.objects.filter(pk=pk).first()
        if obj:
            obj.delete()
            messages.success(request, 'تم حذف نموذج الاستبعاد بنجاح.')
        else:
            messages.warning(request, 'النموذج غير موجود أو تم حذفه بالفعل.')
    return redirect('disposal_list')


@login_required
def disposal_list(request):
    query = request.GET.get('q', '')
    disposals = AssetDisposal.objects.all().order_by('-created_at')
    if query:
        disposals = disposals.filter(
            Q(serial_number__icontains=query) |
            Q(asset_serial__icontains=query) |
            Q(asset_description__icontains=query)
        )
    return render(request, 'forms/disposal_list.html', {'disposals': disposals, 'query': query})