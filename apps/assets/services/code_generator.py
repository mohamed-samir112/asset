"""
توليد الأكواد الهرمية

Category:      MAIN/CAT                           (جزءين)
CategoryType:  BL/BR/LOC/SEC/FLR/MAIN/CAT/CTYPE   (9 أجزاء)
"""
from apps.assets.models import CategoryType


def _pad(value, length):
    """يحوّل الرقم لنص بطول ثابت"""
    return str(value).zfill(length)


def generate_category_type_code(business_line_id, branch_id, location_id,
                                 sector_id, floor_id, category_id,
                                 exclude_pk=None):
    """
    يولّد كود نوع الفئة (9 أجزاء)
    
    exclude_pk: لو بتعدّل كائن موجود، ابعته عشان نتجنب التعارض مع نفسه
    """
    from apps.assets.models import Category

    category = Category.objects.get(pk=category_id)
    main_asset_code = category.main_asset.code
    category_code = category.code

    prefix = (
        f"{business_line_id}/{branch_id}/{location_id}/"
        f"{sector_id}/{floor_id}/{main_asset_code}/{category_code}/"
    )

    # ابحث عن أعلى CTYPE موجود (مع استثناء الكائن الحالي)
    qs = CategoryType.objects.filter(full_code__startswith=prefix)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)

    last = qs.order_by('-full_code').first()

    if last:
        last_ctype = last.full_code.split('/')[-1]
        try:
            next_num = int(last_ctype) + 1
        except ValueError:
            next_num = 1
    else:
        next_num = 1

    ctype = str(next_num).zfill(3)
    return f"{prefix}{ctype}"


def generate_category_code(main_asset_id):
    """
    يولّد كود الفئة (3 أرقام) تلقائي لكل MainAsset
    """
    from apps.assets.models import Category

    last = (
        Category.objects
        .filter(main_asset_id=main_asset_id)
        .order_by('-code')
        .first()
    )

    if last:
        try:
            next_num = int(last.code) + 1
        except ValueError:
            next_num = 1
    else:
        next_num = 1

    return _pad(next_num, 3)  # 001, 002, ...