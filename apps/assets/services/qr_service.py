import os
import re
import qrcode
from django.conf import settings


def generate_qr_for_category_type(category_type):
    # 1. تحديد مسار الحفظ
    qr_dir = os.path.join(settings.MEDIA_ROOT, 'qr_codes')
    os.makedirs(qr_dir, exist_ok=True)

    # 2. تجهيز اسم الملف من full_code الفريد لكل أصل
    raw_code = (category_type.full_code or f"asset_{category_type.pk}").strip()
    code_as_name = raw_code.replace('/', '_').replace(' ', '_')
    safe_filename = re.sub(r'[\\/*?:"<>|]', '-', code_as_name).strip('._ ')

    if not safe_filename:
        safe_filename = f"asset_{category_type.pk}"

    filename = f"{safe_filename}.png"

    # 3. مسار الملف الكامل
    filepath = os.path.join(qr_dir, filename)

    # 4. البيانات اللي هتتحط جوه الـ QR (الكود الكامل)
    qr_data = category_type.full_code

    # 5. توليد الـ QR
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(qr_data)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    img.save(filepath)

    # 6. إرجاع المسار اللي هيتحفظ في الداتابيز
    return f"/media/qr_codes/{filename}"