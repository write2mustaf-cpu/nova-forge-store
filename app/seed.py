from sqlalchemy import func, select

from app.db import Database
from app.models import Category

DEFAULT_CATEGORIES = [
    ("tv", "تطبيقات التلفاز والوسائط", "TV & Media", "TV", 10),
    ("tools", "الأدوات", "Tools", "TL", 20),
    ("games", "الألعاب", "Games", "GM", 30),
    ("music", "الصوت والموسيقى", "Music & Audio", "♪", 40),
    ("security", "الأمان والخصوصية", "Security & Privacy", "SEC", 50),
    ("comm", "التواصل", "Communication", "CH", 60),
    ("productivity", "الإنتاجية", "Productivity", "PR", 70),
    ("books", "الكتب والمراجع", "Books & Reference", "BK", 80),
]


def seed_categories(db: Database) -> None:
    with db.session_scope() as session:
        if session.scalar(select(func.count(Category.id))):
            return
        session.add_all(
            [
                Category(
                    slug=slug,
                    name_ar=name_ar,
                    name_en=name_en,
                    icon=icon,
                    sort_order=sort_order,
                )
                for slug, name_ar, name_en, icon, sort_order in DEFAULT_CATEGORIES
            ]
        )
