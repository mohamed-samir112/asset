from django.db import models


class BusinessLine(models.Model):
    """خطوط الأعمال"""
    code = models.CharField(max_length=10, primary_key=True)
    name = models.CharField(max_length=255)

    class Meta:
        db_table = 'business_lines'
        verbose_name = 'خط أعمال'
        verbose_name_plural = 'خطوط الأعمال'

    def __str__(self):
        return f"{self.code} - {self.name}"


class Branch(models.Model):
    """الفروع"""
    code = models.CharField(max_length=10, primary_key=True)
    name = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'branches'
        verbose_name = 'فرع'
        verbose_name_plural = 'الفروع'
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.name}"


class Location(models.Model):
    """المواقع (شجرة)"""
    code = models.CharField(max_length=20, primary_key=True)
    name = models.CharField(max_length=255)
    parent = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='children'
    )
    branch = models.ForeignKey(
        Branch,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='locations'
    )

    class Meta:
        db_table = 'locations'
        verbose_name = 'موقع'
        verbose_name_plural = 'المواقع'
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.name}"


class Floor(models.Model):
    """الطوابق"""
    code = models.CharField(max_length=10, primary_key=True)
    name = models.CharField(max_length=255)

    class Meta:
        db_table = 'floors'
        verbose_name = 'طابق'
        verbose_name_plural = 'الطوابق'
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.name}"


class SectorGroup(models.Model):
    """مجموعات القطاعات"""
    code = models.CharField(max_length=10, primary_key=True)
    name = models.CharField(max_length=255)

    class Meta:
        db_table = 'sector_groups'
        verbose_name = 'مجموعة قطاعات'
        verbose_name_plural = 'مجموعات القطاعات'
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.name}"


class SectorItem(models.Model):
    """عناصر القطاعات"""
    code = models.CharField(max_length=20, primary_key=True)
    name = models.CharField(max_length=255)
    group = models.ForeignKey(
        SectorGroup,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='items'
    )

    class Meta:
        db_table = 'sector_items'
        verbose_name = 'قطاع'
        verbose_name_plural = 'القطاعات'
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.name}"