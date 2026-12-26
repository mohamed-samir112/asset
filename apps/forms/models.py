from django.db import models
from django.utils import timezone


def generate_serial(model_class):
    """دالة بتولد سيريال أوتوماتيك فريد (6 أرقام)"""
    last_obj = model_class.objects.exclude(serial_number__isnull=True).exclude(serial_number='').order_by('-id').first()
    new_num = 1
    if last_obj and last_obj.serial_number:
        try:
            new_num = int(str(last_obj.serial_number).strip()) + 1
        except ValueError:
            new_num = model_class.objects.count() + 1

    while True:
        serial = str(new_num).zfill(6)
        if not model_class.objects.filter(serial_number=serial).exists():
            return serial
        new_num += 1


# 1. نموذج حيازة أصول
class AssetPossession(models.Model):
    serial_number = models.CharField(max_length=20, unique=True, blank=True, verbose_name='الرقم المسلسل')
    asset_description = models.CharField(max_length=255, verbose_name='وصف الأصل')
    barcode = models.CharField(max_length=100, blank=True, null=True, verbose_name='باركود الأصل')
    supplier_name = models.CharField(max_length=255, blank=True, null=True, verbose_name='اسم المورد')
    invoice_number = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم فاتورة الشراء')
    invoice_date = models.CharField(max_length=100, blank=True, null=True, verbose_name='تاريخ فاتورة الشراء')
    cost_numbers = models.CharField(max_length=100, blank=True, null=True, verbose_name='تكلفة الأصل بالأرقام')
    cost_words = models.CharField(max_length=255, blank=True, null=True, verbose_name='تكلفة الأصل بالحروف')
    # داخل AssetPossession و AssetTransfer و AssetDisposal:
    asset_serial = models.CharField(max_length=100, blank=True, null=True, verbose_name='الرقم المسلسل للأصل')
    department = models.CharField(max_length=255, blank=True, null=True, verbose_name='الإدارة')
    user_name = models.CharField(max_length=255, blank=True, null=True, verbose_name='اسم المستخدم')
    user_title = models.CharField(max_length=255, blank=True, null=True, verbose_name='وظيفة المستخدم')
    asset_receipt_by_user = models.CharField(max_length=255, blank=True, null=True, verbose_name='استلام المستخدم للأصل')
    receipt_date = models.CharField(max_length=100, blank=True, null=True, verbose_name='تاريخ الاستلام')

    purchase_request_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم نموذج طلب شراء')
    account_category = models.CharField(max_length=255, blank=True, null=True, verbose_name='الفئة المحاسبية')
    account_number = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم الحساب')
    room_number = models.CharField(max_length=50, blank=True, null=True, verbose_name='رقم الغرفة')
    expected_life = models.CharField(max_length=50, blank=True, null=True, verbose_name='العمر الافتراضي')
    dep_start_date = models.CharField(max_length=100, blank=True, null=True, verbose_name='تاريخ بدء الإهلاك')
    supplier_account_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم المورد في الدفاتر')
    full_dep_date = models.CharField(max_length=100, blank=True, null=True, verbose_name='تاريخ استهلاك الأصل')

    created_at = models.DateTimeField(auto_now_add=True)
    def save(self, *args, **kwargs):
        if not self.serial_number or not str(self.serial_number).strip():
            self.serial_number = generate_serial(AssetPossession)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"حيازة {self.serial_number} - {self.asset_description}"
# 2. نموذج طلب شراء أصول
class AssetAcquisitionRequest(models.Model):
    serial_number = models.CharField(max_length=20, unique=True, blank=True, verbose_name='الرقم المسلسل')
    request_date = models.CharField(max_length=100, blank=True, null=True, verbose_name='التاريخ')
    requester_name = models.CharField(max_length=255, blank=True, null=True, verbose_name='اسم الطالب')
    department = models.CharField(max_length=255, blank=True, null=True, verbose_name='الإدارة الطالبة')

    items_data = models.TextField(blank=True, default='[]', verbose_name='بيانات الأصناف (JSON)')
    total_amount = models.CharField(max_length=100, blank=True, null=True, verbose_name='إجمالي القيمة التقديرية')
    total_value_words = models.CharField(max_length=255, blank=True, null=True, verbose_name='المبلغ بالحروف')
    purchase_reason = models.TextField(blank=True, null=True, verbose_name='الغرض من الشراء')
    requester_sig_name = models.CharField(max_length=255, blank=True, null=True)
    requester_sig_sign = models.CharField(max_length=255, blank=True, null=True)
    requester_sig_date = models.CharField(max_length=100, blank=True, null=True)

    dept_mgr_sig_name = models.CharField(max_length=255, blank=True, null=True)
    dept_mgr_sig_sign = models.CharField(max_length=255, blank=True, null=True)
    dept_mgr_sig_date = models.CharField(max_length=100, blank=True, null=True)

    fin_ctrl_sig_name = models.CharField(max_length=255, blank=True, null=True)
    fin_ctrl_sig_sign = models.CharField(max_length=255, blank=True, null=True)
    fin_ctrl_sig_date = models.CharField(max_length=100, blank=True, null=True)

    fin_mgr_sig_name = models.CharField(max_length=255, blank=True, null=True)
    fin_mgr_sig_sign = models.CharField(max_length=255, blank=True, null=True)
    fin_mgr_sig_date = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.serial_number:
            self.serial_number = generate_serial(AssetAcquisitionRequest)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"طلب شراء {self.serial_number} - {self.requester_name}"





class AssetTransfer(models.Model):
    serial_number = models.CharField(max_length=20, unique=True, blank=True, verbose_name='الرقم المسلسل')
    asset_description = models.CharField(max_length=255, blank=True, null=True, verbose_name='وصف الأصل')
    barcode = models.CharField(max_length=100, blank=True, null=True, verbose_name='باركود الأصل')
    room_number = models.CharField(max_length=50, blank=True, null=True, verbose_name='رقم الغرفة الموجود بها الأصل')
    book_value = models.CharField(max_length=100, blank=True, null=True, verbose_name='صافي القيمة الدفترية بالأرقام')
    book_value_words = models.CharField(max_length=255, blank=True, null=True, verbose_name='المبلغ بالحروف')

    # تفاصيل الحيازة الجديدة للأصل
    new_department = models.CharField(max_length=255, blank=True, null=True, verbose_name='الإدارة')
    new_user_name = models.CharField(max_length=255, blank=True, null=True, verbose_name='إسم المستخدم')
    new_user_title = models.CharField(max_length=255, blank=True, null=True, verbose_name='وظيفة المستخدم')
    new_room = models.CharField(max_length=50, blank=True, null=True, verbose_name='رقم الغرفة التي سيتواجد بها الأصل')
    new_user_signature = models.CharField(max_length=255, blank=True, null=True, verbose_name='إمضاء المستخدم الجديد للأصل')
    receipt_date = models.CharField(max_length=100, blank=True, null=True, verbose_name='تاريخ الاستلام')
    asset_status = models.CharField(max_length=100, blank=True, null=True, verbose_name='حالة الأصل')
    # داخل AssetPossession و AssetTransfer و AssetDisposal:
    asset_serial = models.CharField(max_length=100, blank=True, null=True, verbose_name='الرقم المسلسل للأصل')
    # تفاصيل انتهاء الحيازة السابقة للأصل
    old_department = models.CharField(max_length=255, blank=True, null=True, verbose_name='الإدارة السابقة')
    old_user_name = models.CharField(max_length=255, blank=True, null=True, verbose_name='إسم المستخدم السابق')
    old_user_title = models.CharField(max_length=255, blank=True, null=True, verbose_name='وظيفة المستخدم السابق')
    old_user_signature = models.CharField(max_length=255, blank=True, null=True, verbose_name='إمضاء المستخدم السابق للأصل')
    handover_date = models.CharField(max_length=100, blank=True, null=True, verbose_name='تاريخ التسليم')

    # خاص بالإدارة المالية
    possession_form_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم نموذج حيازة الأصول الثابتة')
    account_category = models.CharField(max_length=255, blank=True, null=True, verbose_name='الفئة المحاسبية للأصل الثابت في دليل الحسابات')
    account_number = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم حساب الأصل الثابت في دليل الحسابات')

    # التوقيعات (إعداد واعتماد)
    prep_name = models.CharField(max_length=255, blank=True, null=True)
    prep_title = models.CharField(max_length=255, blank=True, null=True)
    prep_sign = models.CharField(max_length=255, blank=True, null=True)
    prep_date = models.CharField(max_length=100, blank=True, null=True)

    appr_name = models.CharField(max_length=255, blank=True, null=True)
    appr_title = models.CharField(max_length=255, blank=True, null=True)
    appr_sign = models.CharField(max_length=255, blank=True, null=True)
    appr_date = models.CharField(max_length=100, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.serial_number:
            self.serial_number = generate_serial(AssetTransfer)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"نقل حيازة {self.serial_number} - {self.asset_description}"

# 4. نموذج استبعاد أصول
class AssetDisposal(models.Model):
    serial_number = models.CharField(max_length=20, unique=True, blank=True, verbose_name='الرقم المسلسل')
    asset_description = models.CharField(max_length=255, blank=True, null=True, verbose_name='وصف الأصل')
    barcode = models.CharField(max_length=100, blank=True, null=True, verbose_name='باركود الأصل')
    # داخل AssetPossession و AssetTransfer و AssetDisposal:
    asset_serial = models.CharField(max_length=100, blank=True, null=True, verbose_name='الرقم المسلسل للأصل')
    disposal_value = models.CharField(max_length=100, blank=True, null=True, verbose_name='صافي القيمة الدفترية بالأرقام')
    disposal_value_words = models.CharField(max_length=255, blank=True, null=True, verbose_name='المبلغ بالحروف (القيمة الدفترية)')
    acc_dep_value = models.CharField(max_length=100, blank=True, null=True, verbose_name='مجمع إهلاك الأصل بالأرقام')
    acc_dep_words = models.CharField(max_length=255, blank=True, null=True, verbose_name='المبلغ بالحروف (مجمع الإهلاك)')

    # تفاصيل حيازة الأصل
    department = models.CharField(max_length=255, blank=True, null=True, verbose_name='الإدارة')
    user_name = models.CharField(max_length=255, blank=True, null=True, verbose_name='إسم المستخدم')
    user_title = models.CharField(max_length=255, blank=True, null=True, verbose_name='وظيفة المستخدم')
    user_signature = models.CharField(max_length=255, blank=True, null=True, verbose_name='إمضاء المستخدم للأصل')
    receipt_date = models.CharField(max_length=100, blank=True, null=True, verbose_name='تاريخ الإستلام')
    asset_condition = models.CharField(max_length=100, blank=True, null=True, verbose_name='حالة الأصل')

    # تفاصيل إستبعاد الأصل
    disposal_reason = models.CharField(max_length=100, blank=True, null=True, verbose_name='سبب الإستبعاد')
    purchase_date = models.CharField(max_length=100, blank=True, null=True, verbose_name='تاريخ شراء الأصل')
    usage_start_date = models.CharField(max_length=100, blank=True, null=True, verbose_name='تاريخ بدء الإستخدام الفعلى للأصل')
    condition_at_purchase = models.CharField(max_length=100, blank=True, null=True, verbose_name='الحالة الفنية للأصل وقت الشراء')
    sale_value = models.CharField(max_length=100, blank=True, null=True, verbose_name='قيمة بيع الأصل بالأرقام')
    sale_value_words = models.CharField(max_length=255, blank=True, null=True, verbose_name='المبلغ بالحروف (قيمة البيع)')
    profit_loss = models.CharField(max_length=100, blank=True, null=True, verbose_name='الربح / الخسارة الناتج عن البيع بالأرقام')
    profit_loss_words = models.CharField(max_length=255, blank=True, null=True, verbose_name='المبلغ بالحروف (الربح / الخسارة)')

    # خاص بالإدارة المالية
    possession_form_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم نموذج حيازة الأصول الثابتة')
    account_category = models.CharField(max_length=255, blank=True, null=True, verbose_name='الفئة المحاسبية للأصل الثابت في دليل الحسابات')
    account_number = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم حساب الأصل الثابت في دليل الحسابات')

    # التوقيعات والتواريخ
    prep_sign = models.CharField(max_length=255, blank=True, null=True)
    prep_date = models.CharField(max_length=100, blank=True, null=True)
    fin_mgr_sign = models.CharField(max_length=255, blank=True, null=True)
    fin_mgr_date = models.CharField(max_length=100, blank=True, null=True)
    sector_head_sign = models.CharField(max_length=255, blank=True, null=True)
    sector_head_date = models.CharField(max_length=100, blank=True, null=True)
    ceo_sign = models.CharField(max_length=255, blank=True, null=True)
    ceo_date = models.CharField(max_length=100, blank=True, null=True)

    asset_receipt_by_user = models.CharField(max_length=255, blank=True, null=True, verbose_name='استلام المستخدم للأصل')
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.serial_number:
            self.serial_number = generate_serial(AssetDisposal)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"استبعاد {self.serial_number} - {self.asset_description}"