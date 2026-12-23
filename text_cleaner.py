# -*- coding: utf-8 -*-
"""
وحدة تنظيف النصوص الخاصة بالمهمة الثالثة (Python).
توفر دالة التنظيف الأساسية (المطابقة للمهمة الثانية) ودالة التنظيف المحسّنة لرفع دقة التصنيف.
"""

import re  # مكتبة التعابير النمطية لتنظيف النصوص واستبدال الأنماط


# قائمة كلمات التوقف الإنجليزية مع الإبقاء المتعمد على كلمات النفي والتأكيد (not, no, nor, but, very)
# لأنها تغير قطبية المشاعر أو شدتها بشكل مباشر
CUSTOM_STOP_WORDS = sorted([
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
    "any", "are", "as", "at", "be", "because", "been", "before", "being", "below",
    "between", "both", "by", "can", "did", "do", "does", "doing", "down", "during",
    "each", "few", "for", "from", "further", "had", "has", "have", "having", "he", "her",
    "here", "hers", "herself", "him", "himself", "his", "how", "i", "if", "in", "into",
    "is", "it", "its", "itself", "just", "me", "more", "most", "my", "myself", "now",
    "of", "off", "on", "once", "only", "or", "other", "our", "ours", "ourselves", "out",
    "over", "own", "s", "same", "she", "should", "so", "some", "such", "t", "than", "that",
    "the", "their", "theirs", "them", "themselves", "then", "there", "these", "they", "this",
    "those", "through", "to", "too", "under", "until", "up", "was", "we", "were", "what",
    "when", "where", "which", "while", "who", "whom", "why", "will", "with", "you", "your",
    "yours", "yourself", "yourselves"
])


def clean_text_baseline(text: str) -> str:
    """
    دالة التنظيف الأساسية المطابقة لمنهجية المهمة الثانية:
    - تحويل الحروف إلى صغيرة
    - إزالة الروابط والمنشن (@username)
    - الإبقاء على الحروف العربية والإنجليزية والفواصل العليا
    """
    if not isinstance(text, str) or not text.strip():
        return ""  # إرجاع نص فارغ إذا كان الإدخال فارغاً أو ليس نصاً

    text = text.lower()  # توحيد حالة الحروف الإنجليزية إلى أحرف صغيرة
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)  # حذف الروابط الإلكترونية
    text = re.sub(r"@\w+", " ", text)  # حذف الإشارات إلى الحسابات
    text = re.sub(r"[^a-zA-Z\u0600-\u06FF\s']", " ", text)  # الإبقاء على الحروف العربية والإنجليزية والفاصلة العليا
    return re.sub(r"\s+", " ", text).strip()  # توحيد المسافات وحذف الفراغات الزائدة


def clean_text_enhanced(text: str) -> str:
    """
    دالة تنظيف محسّنة تستخدم في مرحلة تحسين دقة النموذج:
    - تحفظ علامات التعجب (!) والاستفهام (?) كرموز دالة على قوة المشاعر
    - تستبدل الروابط والمنشن برموز موحدة بدلاً من حذفها كلياً
    - تقلص تكرار الحروف المبالغ فيه (مثل loooove -> loove)
    - توحّد بعض الحروف العربية (الألف والتاء المربوطة والياء)
    """
    if not isinstance(text, str) or not text.strip():
        return ""

    text = text.lower()  # تحويل الأحرف الإنجليزية لحروف صغيرة
    text = re.sub(r"https?://\S+|www\.\S+", " urltoken ", text)  # استبدال الرابط برمز موحد
    text = re.sub(r"@\w+", " usertoken ", text)  # استبدال اسم المستخدم برمز موحد

    # توحيد الأشكال المتشابهة في اللغة العربية لتحسين التطابق
    for src, dst in [("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")]:
        text = text.replace(src, dst)

    # تقليص الحروف المكررة أكثر من مرتين متتاليتين (مثل: happyyyy -> happyy)
    text = re.sub(r"(.)\1{2,}", r"\1\1", text)

    # تحويل علامات التعجب والاستفهام إلى كلمات رمزية واضحة يلتقطها TF-IDF
    text = re.sub(r"!+", " exclammark ", text)
    text = re.sub(r"\?+", " questionmark ", text)

    # الإبقاء على الحروف العربية والإنجليزية والأرقام والفواصل العليا
    text = re.sub(r"[^a-zA-Z0-9\u0600-\u06FF\s']", " ", text)
    return re.sub(r"\s+", " ", text).strip()
