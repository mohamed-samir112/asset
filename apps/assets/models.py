from django.db import models
from apps.reference.models import (
    BusinessLine, Branch, Location,
    Floor, SectorGroup, SectorItem
)

from django.conf import settings

# ============================================================
# 1) الأصل الرئيسي (7 أنواع + إضافة)
# ============================================================

class MainAsset(models.Model):
    """الأصل الرئيسي"""
    code = models.CharField(max_length=10, primary_key=True)
    name_ar = models.CharField(max_length=255, unique=True)
    name_en = models.CharField(max_length=255, blank=True)
    depreciation_years = models.PositiveIntegerField(default=0, verbose_name='عدد سنوات الإهلاك')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'main_assets'
        verbose_name = 'فئة الأصول'       # ← هنا
        verbose_name_plural = 'فئات الأصول' # ← وهنا
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.name_ar}"


# ============================================================
# 2) الفئة
# ============================================================
class Category(models.Model):
    """مجموعة الأصول - الكود: BL/BR/LOC/SEC/FLR/MAIN/CAT"""
    main_asset = models.ForeignKey(
        MainAsset, on_delete=models.PROTECT,
        related_name='categories',
        verbose_name='الأصل الرئيسي'
    )
    code = models.CharField(max_length=10, verbose_name='الكود')
    name_ar = models.CharField(max_length=255, verbose_name='الاسم بالعربي')
    name_en = models.CharField(max_length=255, blank=True, verbose_name='الاسم بالإنجليزي')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'categories'
        verbose_name = 'مجموعة الأصول'         # ← هنا
        verbose_name_plural = 'مجموعات الأصول' # ← وهنا
        unique_together = [['main_asset', 'code']]
        ordering = ['main_asset', 'code']

    @property
    def full_code(self):
        return f"{self.main_asset.code}/{self.code}"

    def __str__(self):
        return f"{self.full_code} - {self.name_ar}"

    def save(self, *args, **kwargs):
        if not self.pk and not self.code:
            from apps.assets.services.code_generator import (
                generate_category_code
            )
            self.code = generate_category_code(self.main_asset_id)
        super().save(*args, **kwargs)
# ============================================================
# 3) نوع الفئة (الشغل كله هنا)
# ============================================================

class CategoryType(models.Model):
    """نوع الأصول - الكود: BL/BR/LOC/SEC/FLR/MAIN/CAT/CTYPE"""

    EFFICIENCY_CHOICES = [
        ('working', 'يعمل بكفاءة'),
        ('working_50', 'كفاءة 50%'),
        ('valid_unused', 'صالح ولكن غير مستخدم'),
        ('needs_repair', 'لا يعمل ويحتاج إلى إصلاح'),
        ('not_working_after_repair', 'لا يعمل بعد الإصلاح'),
        ('under_repair', 'لا يعمل وجارى الإصلاح'),
        ('not_repairable', 'لا يعمل ولا يمكن إصلاحه'),
        ('damaged', 'تالف'),
        ('excluded', 'إستبعاد'),  # <--- السطر الجديد
    ]

    CONDITION_CHOICES = [
        ('new', 'جديد'),
        ('used', 'مستعمل'),
    ]

    # الكود الكامل (9 أجزاء)
    full_code = models.CharField(
        max_length=120, unique=True,
        verbose_name='الكود الكامل'
    )

    # المكان (5 أجزاء)
    business_line = models.ForeignKey(
        BusinessLine, on_delete=models.PROTECT,
        verbose_name='خط الأعمال'
    )
    branch = models.ForeignKey(
        Branch, on_delete=models.PROTECT,
        verbose_name='الفرع'
    )
    location = models.ForeignKey(
        Location, on_delete=models.PROTECT,
        verbose_name='الموقع'
    )
    sector = models.ForeignKey(
        SectorItem, on_delete=models.PROTECT,
        verbose_name='القطاع'
    )
    floor = models.ForeignKey(
        Floor, on_delete=models.PROTECT,
        null=True, blank=True,   # ← ضيف السطر ده عشان يسمح بالفراغ
        verbose_name='الطابق'
    )

    # الفئة - CASCADE عشان الحذف يشتغل مع صفحة التأكيد
    category = models.ForeignKey(
        Category, on_delete=models.CASCADE,
        related_name='types',
        verbose_name='مجموعة أصول'
    )

    # اسم النوع
    name_ar = models.CharField(max_length=255, verbose_name='الاسم بالعربي')
    name_en = models.CharField(max_length=255, blank=True, verbose_name='الاسم بالإنجليزي')

    # الحالة الفنية
    efficiency = models.CharField(
        max_length=30,
        choices=EFFICIENCY_CHOICES,
        default='working',
        verbose_name='الحالة الفنية'
    )
    # حالة الاستحواذ
    condition_type = models.CharField(
        max_length=10,
        choices=CONDITION_CHOICES,
        default='new',
        verbose_name='حالة الاستحواذ'
    )
        # السعر وتاريخ الشراء
    price = models.DecimalField(
        max_digits=15, decimal_places=2, 
        null=True, blank=True, 
        verbose_name='السعر'
    )
    purchase_date = models.DateField(
        null=True, blank=True, 
        verbose_name='تاريخ الشراء'
    )
        # الضمان
    warranty_years = models.PositiveIntegerField(default=0, verbose_name='عدد سنوات الضمان')
        # الحقول الجديدة (الموديل والسيريال)
    model = models.CharField(max_length=255, blank=True, null=True, verbose_name='الموديل')
    serial_number = models.CharField(max_length=255, blank=True, null=True, unique=True, verbose_name='السيريال')
        # حقول السيارات (اختيارية - للأصل 005 بس)
    car_plate_number = models.CharField(max_length=50, blank=True, null=True, verbose_name='رقم اللوحة')
    car_motor_number = models.CharField(max_length=50, blank=True, null=True, verbose_name='رقم الموتور')
    car_chassis_number = models.CharField(max_length=50, blank=True, null=True, verbose_name='رقم الشاسيه')
    car_model_year = models.CharField(max_length=20, blank=True, null=True, verbose_name='موديل السيارة')
    is_insured = models.BooleanField(default=False, verbose_name='مؤمَّن عليه ')

        # الحقول الجديدة (أرقام الغرف والنماذج)
    room_number = models.CharField(max_length=50, blank=True, null=True, verbose_name='رقم الغرفة')
    purchase_form_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم نموذج طلب شراء أصول ثابتة')
    possession_form_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم نموذج حيازة أصول ثابتة')
    transfer_form_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم نموذج نقل حيازة أصول ثابتة')
    disposal_form_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم نموذج إستبعاد أصول ثابتة')
     
    qr_code = models.CharField(max_length=255, blank=True, verbose_name='QR Code')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='أضيف بواسطة')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'category_types'
        verbose_name = 'نوع الأصل'         # ← هنا
        verbose_name_plural = 'أنواع الأصول' # ← وهنا
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['branch']),
            models.Index(fields=['category']),
        ]

    def __str__(self):
        return f"{self.full_code} - {self.name_ar}"

    def save(self, *args, **kwargs):
        from apps.assets.services.code_generator import (
            generate_category_type_code
        )
        from apps.assets.services.qr_service import (
            generate_qr_for_category_type
        )

        if not self.pk:
            # ===== كائن جديد =====
            self.full_code = generate_category_type_code(
                self.business_line_id,
                self.branch_id,
                self.location_id,
                self.sector_id,
                self.floor_id,
                self.category_id,
            )
            super().save(*args, **kwargs)

            if not self.qr_code:
                self.qr_code = generate_qr_for_category_type(self)
                CategoryType.objects.filter(pk=self.pk).update(
                    qr_code=self.qr_code
                )
        else:
            # ===== تعديل =====
            old = CategoryType.objects.filter(pk=self.pk).first()

            if old:
                # هل الأجزاء الأساسية اتغيرت؟
                changed = (
                    old.business_line_id != self.business_line_id or
                    old.branch_id != self.branch_id or
                    old.location_id != self.location_id or
                    old.sector_id != self.sector_id or
                    old.floor_id != self.floor_id or
                    old.category_id != self.category_id
                )

                if changed:
                    # امسح QR القديم من الملفات
                    if old.qr_code:
                        import os
                        from django.conf import settings
                        old_qr_path = old.qr_code.replace('/media/', '')
                        old_qr_full = os.path.join(settings.MEDIA_ROOT, old_qr_path)
                        if os.path.exists(old_qr_full):
                            try:
                                os.remove(old_qr_full)
                            except Exception:
                                pass

                    # ولّد كود جديد (استثني نفسه)
                    self.full_code = generate_category_type_code(
                        self.business_line_id,
                        self.branch_id,
                        self.location_id,
                        self.sector_id,
                        self.floor_id,
                        self.category_id,
                        exclude_pk=self.pk,
                    )
                    # امسح الـ qr_code عشان يتولّد جديد
                    self.qr_code = ''

            super().save(*args, **kwargs)

            # ولّد QR جديد لو الكود اتغير
            if not self.qr_code:
                self.qr_code = generate_qr_for_category_type(self)
                CategoryType.objects.filter(pk=self.pk).update(
                    qr_code=self.qr_code
                )
        # ===== حسابات الإهلاك (القسط الثابت) =====

    def get_depreciation_for_period(self, start_date, end_date):
        """حساب الإهلاك لفترة معينة (من تاريخ لـ تاريخ)"""
        from datetime import date
        if not self.purchase_date or not self.category.main_asset.depreciation_years:
            return 0, 0, float(self.price or 0)

        # لو تاريخ الشراء بعد نهاية الفترة، يبقى الأصل مش موجود في الفترة دي
        if self.purchase_date > end_date:
            return 0, 0, float(self.price or 0)

        # نحدد بداية الحساب (تاريخ الشراء أو بداية الفترة أيهما أحدث)
        calc_start = max(self.purchase_date, start_date)
        
        # نحسب الأيام من بداية الحساب لحد نهاية الفترة
        days_passed = (end_date - calc_start).days
        if days_passed <= 0:
            return 0, 0, float(self.price or 0)

        # تحويل الأيام لشهور
        months_passed = days_passed / 30.44
        
        monthly_dep = float(self.price) / (self.category.main_asset.depreciation_years * 12)
        acc_dep = months_passed * monthly_dep
        
        # مجمع الإهلاك مينفعش يزيد عن سعر الشراء
        if acc_dep > float(self.price):
            acc_dep = float(self.price)
            
        book_value = float(self.price) - acc_dep
        return monthly_dep, acc_dep, book_value
    @property
    def annual_depreciation(self):
        if not self.price or not self.category.main_asset.depreciation_years:
            return 0
        return float(self.price) / self.category.main_asset.depreciation_years

    @property
    def monthly_depreciation(self):
        return self.annual_depreciation / 12

    @property
    def accumulated_depreciation(self):
        if not self.purchase_date or not self.category.main_asset.depreciation_years:
            return 0
            
        from datetime import date
        import calendar
        
        today = date.today()
        
        # لو تاريخ الشراء في المستقبل
        if today <= self.purchase_date:
            return 0
            
        # 1. حساب الإهلاك السنوي والشهري
        annual_dep = float(self.price) / self.category.main_asset.depreciation_years
        monthly_dep = annual_dep / 12
        
        # 2. حساب الشهور الكاملة اللي عدت
        months_passed = (today.year - self.purchase_date.year) * 12 + (today.month - self.purchase_date.month)
        
        # لو إحنا لسه في نفس شهر الشراء أو مكملناش الشهر، منخصمش شهر كامل
        if today.day < self.purchase_date.day:
            months_passed -= 1
            
        if months_passed < 0: months_passed = 0
        
        # 3. حساب الأيام اللي عدت في الشهر الحالي (عشان نحسبها بنسبة وتناسب)
        # بنجيب عدد أيام الشهر الحالي (مثلاً نوفمبر 30 يوم، فبراير 28 أو 29)
        days_in_current_month = calendar.monthrange(today.year, today.month)[1]
        
        # الإهلاك اليومي في الشهر الحالي
        daily_dep = monthly_dep / days_in_current_month
        
        # عدد الأيام اللي عدت في الشهر الحالي (من بداية الشهر لحد النهاردة)
        days_passed_in_current_month = today.day
        
        # 4. مجمع الإهلاك = (الشهور الكاملة × الشهري) + (أيام الشهر الحالي × اليومي)
        acc_dep = (months_passed * monthly_dep) + (days_passed_in_current_month * daily_dep)
        
        # 5. تأمين: المجمع مينفعش يعدي السعر
        if acc_dep > float(self.price):
            return float(self.price)
            
        return round(acc_dep, 2)

    
    @property
    def book_value(self):
        if not self.price:
            return 0
        
        # بنطرح المجمع (اللي بقى مقرب) من السعر
        val = float(self.price) - self.accumulated_depreciation
        
        if val <= 0:
            return 0
            
        return round(val, 2)

    @property
    def is_fully_depreciated(self):
        """هل الأصل مستهلك دفترياً (صافي القيمة الدفترية = 0)؟"""
        return self.book_value <= 0

    @property
    def warranty_end_date(self):
        """تاريخ انتهاء الضمان"""
        if self.purchase_date and self.warranty_years > 0:
            from datetime import date
            try:
                # بنضيف عدد السنين لتاريخ الشراء
                end_date = self.purchase_date.replace(year=self.purchase_date.year + self.warranty_years)
                return end_date
            except ValueError:
                # لو التاريخ غلط (زي 29 فبراير)
                return self.purchase_date.replace(year=self.purchase_date.year + self.warranty_years, day=28)
        return None

    @property
    def is_under_warranty(self):
        """هل الأصل لسه في الضمان؟"""
        if not self.warranty_end_date:
            return False
        from datetime import date
        return date.today() <= self.warranty_end_date
    

# ============================================================
# 4) حركات   أنواع الأصول

# ============================================================

class AssetMovement(models.Model):
    """حركات أنواع الأصول والسيارات"""
    MOVEMENT_CHOICES = [
        ('transfer_branch', 'نقل من فرع لفرع'),
        ('transfer_location', 'نقل من موقع لموقع (داخل نفس الفرع)'),
        ('maintenance', 'إدخال للصيانة'),
        ('return_maintenance', 'استلام من الصيانة'),
        ('dispose', 'استبعاد'),
    ]

    # نوع الأصل (لو الحركة لأصل عادي)
    category_type = models.ForeignKey(
        CategoryType,
        on_delete=models.CASCADE,
        related_name='movements',
        verbose_name='نوع الأصل',
        null=True, blank=True
    )
    
    # السيارة (لو الحركة لسيارة)
    vehicle = models.ForeignKey(
        'Vehicle',
        on_delete=models.CASCADE,
        related_name='movements',
        verbose_name='السيارة',
        null=True, blank=True
    )

    movement_type = models.CharField(
        max_length=20,
        choices=MOVEMENT_CHOICES,
        verbose_name='نوع الحركة'
    )
    from_branch = models.ForeignKey(
        Branch, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='movements_from',
        verbose_name='من فرع'
    )
    to_branch = models.ForeignKey(
        Branch, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='movements_to',
        verbose_name='إلى فرع'
    )
    from_location = models.ForeignKey(
        Location, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='movements_from',
        verbose_name='من موقع'
    )
    to_location = models.ForeignKey(
        Location, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='movements_to',
        verbose_name='إلى موقع'
    )
    to_floor = models.ForeignKey(
        'reference.Floor', 
        null=True, blank=True, 
        on_delete=models.SET_NULL, 
        related_name='movements_to_floor'
    )
    to_sector = models.ForeignKey(
        'reference.SectorItem', 
        null=True, blank=True, 
        on_delete=models.SET_NULL, 
        related_name='movements_to_sector'
    )
    to_room = models.CharField(max_length=50, blank=True, null=True, verbose_name='إلى غرفة')
    to_possession = models.CharField(max_length=100, blank=True, null=True, verbose_name='إلى حيازة')
    from_employee = models.CharField(max_length=255, blank=True, verbose_name='من موظف')
    to_employee = models.CharField(max_length=255, blank=True, verbose_name='إلى موظف')
    movement_date = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الحركة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='سجلت بواسطة')
    class Meta:
        db_table = 'asset_movements'
        verbose_name = 'حركة'
        verbose_name_plural = 'الحركات'
        ordering = ['-movement_date']

    def __str__(self):
        if self.category_type:
            return f"{self.category_type.full_code} - {self.get_movement_type_display()}"
        elif self.vehicle:
            return f"{self.vehicle.barcode} - {self.get_movement_type_display()}"
        return f"حركة رقم {self.id} - {self.get_movement_type_display()}"



# ============================================================
# 5) السيارات (مستقلة عن أنواع الأصول)
# ============================================================

class Vehicle(models.Model):
    """موديل خاص بالسيارات فقط"""
    
    EFFICIENCY_CHOICES = CategoryType.EFFICIENCY_CHOICES
    CONDITION_CHOICES = CategoryType.CONDITION_CHOICES

    # كود السيارة اليدوي (اللي بتكتبه إنت)
    manual_code = models.CharField(max_length=50, unique=True, verbose_name='كود السيارة', null=True, blank=True)
    
    # الباركود الأوتوماتيك (اللي بيتولد)
    barcode = models.CharField(max_length=120, unique=True, blank=True, verbose_name='باركود السيارة')
    
    # المكان
    business_line = models.ForeignKey(BusinessLine, on_delete=models.PROTECT, verbose_name='خط الأعمال')
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, verbose_name='الفرع')
    location = models.ForeignKey(Location, on_delete=models.PROTECT, verbose_name='الموقع')
    sector = models.ForeignKey(SectorItem, on_delete=models.PROTECT, verbose_name='القطاع')
    
    # نوع السيارة (بيختارها من الفئات اللي تحت أصل 005)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name='الفئة (نوع السيارة)', null=True)

    # البيانات الأساسية
    name = models.CharField(max_length=255, verbose_name='اسم / موديل السيارة')
    plate_number = models.CharField(max_length=50, blank=True, null=True, unique=True, verbose_name='رقم اللوحة')
    motor_number = models.CharField(max_length=50, blank=True, null=True, unique=True, verbose_name='رقم الموتور')
    chassis_number = models.CharField(max_length=50, blank=True, null=True, unique=True, verbose_name='رقم الشاسيه')
    model_year = models.CharField(max_length=20, blank=True, verbose_name='موديل السنة')
    price = models.DecimalField(
        max_digits=15, decimal_places=2, 
        null=True, blank=True, 
        verbose_name='السعر'
    )
    purchase_date = models.DateField(
        null=True, blank=True, 
        verbose_name='تاريخ الشراء'
    )
    
    # الحالة
    efficiency = models.CharField(max_length=30, choices=EFFICIENCY_CHOICES, default='working', verbose_name='الحالة الفنية')
    condition_type = models.CharField(max_length=10, choices=CONDITION_CHOICES, default='new', verbose_name='حالة الاستحواذ')
    
    is_insured = models.BooleanField(default=False, verbose_name='مؤمَّن عليه')
        # الحقول الجديدة
    purchase_form_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم نموذج طلب شراء أصول ثابتة')
    possession_form_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم نموذج حيازة أصول ثابتة')
    transfer_form_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم نموذج نقل حيازة أصول ثابتة')
    disposal_form_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='رقم نموذج إستبعاد أصول ثابتة')
    qr_code = models.CharField(max_length=255, blank=True, verbose_name='QR Code')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')

    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='أضيف بواسطة')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'vehicles'
        verbose_name = 'سيارة'
        verbose_name_plural = 'السيارات'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.manual_code} - {self.name}"

    def save(self, *args, **kwargs):
        from apps.assets.services.code_generator import _pad
        import os
        import qrcode
        from django.conf import settings

        if not self.pk:
            # 1. توليد الباركود (الطابق هيتثبت 00، والأصل 005)
            prefix = (
                f"{self.business_line_id}/{self.branch_id}/{self.location_id}/"
                f"{self.sector_id}/99/005/{self.category.code}/"
            )
            
            # بندور في الباركود القديم عشان نكمل التسلسل
            last = Vehicle.objects.filter(barcode__startswith=prefix).order_by('-id').first()
            if last:
                try:
                    last_serial = int(last.barcode.split('/')[-1])
                    next_num = last_serial + 1
                except ValueError:
                    next_num = 1
            else:
                next_num = 1
                
            serial = _pad(next_num, 3)
            self.barcode = f"{prefix}{serial}"
            
        super().save(*args, **kwargs)

        # 2. توليد QR للسيارة (بياخد الباركود كبيانات)
        if not self.qr_code:
            qr_dir = os.path.join(settings.MEDIA_ROOT, 'qr_codes')
            os.makedirs(qr_dir, exist_ok=True)
            
            safe_code = self.barcode.replace('/', '_')
            filename = f"vehicle_{safe_code}.png"
            filepath = os.path.join(qr_dir, filename)
            
            qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=10, border=4)
            
            # هنا بنحط الباركود بس
            qr.add_data(self.barcode)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            img.save(filepath)
            
            self.qr_code = f"/media/qr_codes/{filename}"
            Vehicle.objects.filter(pk=self.pk).update(qr_code=self.qr_code)

        # ===== حسابات الإهلاك (القسط الثابت) =====

    

    def get_depreciation_for_period(self, start_date, end_date):
        """حساب الإهلاك لفترة معينة (من تاريخ لـ تاريخ)"""
        from datetime import date
        if not self.purchase_date or not self.category.main_asset.depreciation_years:
            return 0, 0, float(self.price or 0)

        # لو تاريخ الشراء بعد نهاية الفترة، يبقى الأصل مش موجود في الفترة دي
        if self.purchase_date > end_date:
            return 0, 0, float(self.price or 0)

        # نحدد بداية الحساب (تاريخ الشراء أو بداية الفترة أيهما أحدث)
        calc_start = max(self.purchase_date, start_date)
        
        # نحسب الأيام من بداية الحساب لحد نهاية الفترة
        days_passed = (end_date - calc_start).days
        if days_passed <= 0:
            return 0, 0, float(self.price or 0)

        # تحويل الأيام لشهور
        months_passed = days_passed / 30.44
        
        monthly_dep = float(self.price) / (self.category.main_asset.depreciation_years * 12)
        acc_dep = months_passed * monthly_dep
        
        # مجمع الإهلاك مينفعش يزيد عن سعر الشراء
        if acc_dep > float(self.price):
            acc_dep = float(self.price)
            
        book_value = float(self.price) - acc_dep
        return monthly_dep, acc_dep, book_value



    @property
    def annual_depreciation(self):
        if not self.price or not self.category.main_asset.depreciation_years:
            return 0
        return float(self.price) / self.category.main_asset.depreciation_years

    @property
    def monthly_depreciation(self):
        return self.annual_depreciation / 12

    @property
    def accumulated_depreciation(self):
        if not self.purchase_date or not self.category.main_asset.depreciation_years:
            return 0
            
        from datetime import date
        import calendar
        
        today = date.today()
        
        # لو تاريخ الشراء في المستقبل
        if today <= self.purchase_date:
            return 0
            
        # 1. حساب الإهلاك السنوي والشهري
        annual_dep = float(self.price) / self.category.main_asset.depreciation_years
        monthly_dep = annual_dep / 12
        
        # 2. حساب الشهور الكاملة اللي عدت
        months_passed = (today.year - self.purchase_date.year) * 12 + (today.month - self.purchase_date.month)
        
        # لو إحنا لسه في نفس شهر الشراء أو مكملناش الشهر، منخصمش شهر كامل
        if today.day < self.purchase_date.day:
            months_passed -= 1
            
        if months_passed < 0: months_passed = 0
        
        # 3. حساب الأيام اللي عدت في الشهر الحالي (عشان نحسبها بنسبة وتناسب)
        # بنجيب عدد أيام الشهر الحالي (مثلاً نوفمبر 30 يوم، فبراير 28 أو 29)
        days_in_current_month = calendar.monthrange(today.year, today.month)[1]
        
        # الإهلاك اليومي في الشهر الحالي
        daily_dep = monthly_dep / days_in_current_month
        
        # عدد الأيام اللي عدت في الشهر الحالي (من بداية الشهر لحد النهاردة)
        days_passed_in_current_month = today.day
        
        # 4. مجمع الإهلاك = (الشهور الكاملة × الشهري) + (أيام الشهر الحالي × اليومي)
        acc_dep = (months_passed * monthly_dep) + (days_passed_in_current_month * daily_dep)
        
        # 5. تأمين: المجمع مينفعش يعدي السعر
        if acc_dep > float(self.price):
            return float(self.price)
            
        return round(acc_dep, 2)

    @property
    def book_value(self):
        if not self.price:
            return 0
        return float(self.price) - self.accumulated_depreciation

    



class InventorySession(models.Model):
    """جلسة جرد"""
    STATUS_CHOICES = [
        ('open', 'مفتوحة (جاري الجرد)'),
        ('closed', 'مغلقة (تمت المراجعة)'),
    ]
    
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, null=True, blank=True, verbose_name='الفرع')
    location = models.ForeignKey(Location, on_delete=models.CASCADE, verbose_name='الموقع', null=True, blank=True) # ضفنا الموقع
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, verbose_name='بواسطة') # ضفنا المستخدم
    
    start_date = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ البدء')
    end_date = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الإغلاق')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='open', verbose_name='الحالة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='أنشئت بواسطة')
    class Meta:
        verbose_name = 'جلسة جرد'
        verbose_name_plural = 'جلسات الجرد'

    def __str__(self):
        return f"جرد {self.branch.name} - {self.start_date.strftime('%Y-%m-%d')}"
class InventoryItem(models.Model):
    """الأصول اللي تم مسحها في الجلسة"""
    session = models.ForeignKey(InventorySession, on_delete=models.CASCADE, related_name='scanned_items')
    full_code = models.CharField(max_length=120, verbose_name='الكود الكامل للأصل')
    scan_time = models.DateTimeField(auto_now_add=True, verbose_name='وقت المسح')
    is_found = models.BooleanField(default=True, verbose_name='تم العثور عليه')

    class Meta:
        verbose_name = 'أصل في الجرد'
        verbose_name_plural = 'الأصول في الجرد'