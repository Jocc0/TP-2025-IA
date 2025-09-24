
from sqlalchemy import (
    create_engine, Column, Integer, String, Text, ForeignKey, UniqueConstraint, Table
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

Base = declarative_base()

class Book(Base):
    __tablename__ = "books"
    id = Column(Integer, primary_key=True)
    code = Column(String(32), nullable=False)
    title = Column(String(255), nullable=True)
    language = Column(String(8), default="en", nullable=False)
    sections = relationship("Section", back_populates="book", cascade="all, delete-orphan")
    __table_args__ = (UniqueConstraint("code", "language", name="uq_book_code_lang"),)

class Section(Base):
    __tablename__ = "sections"
    id = Column(Integer, primary_key=True)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False)
    number = Column(String(32), nullable=False)
    title = Column(String(255), nullable=True)
    content_html = Column(Text, nullable=True)
    book = relationship("Book", back_populates="sections")
    out_links = relationship("Link", back_populates="from_section", cascade="all, delete-orphan")
    __table_args__ = (UniqueConstraint("book_id", "number", name="uq_section_book_number"),)

class Link(Base):
    __tablename__ = "links"
    id = Column(Integer, primary_key=True)
    from_section_id = Column(Integer, ForeignKey("sections.id"), nullable=False)
    to_section_number = Column(String(32), nullable=False)
    label = Column(String(255), nullable=True)
    from_section = relationship("Section", back_populates="out_links")

# --- Hero (MVP) ---
hero_disciplines = Table(
    "hero_disciplines", Base.metadata,
    Column("hero_id", ForeignKey("heroes.id"), primary_key=True),
    Column("discipline_id", ForeignKey("disciplines.id"), primary_key=True),
)

class Hero(Base):
    __tablename__ = "heroes"
    id = Column(Integer, primary_key=True)
    name = Column(String(64), nullable=False)
    language = Column(String(8), default="en", nullable=False)
    combat_skill = Column(Integer, nullable=False)
    endurance = Column(Integer, nullable=False)
    gold = Column(Integer, default=0)
    backpack_size = Column(Integer, default=8)
    current_book_code = Column(String(32), nullable=True)
    current_section = Column(String(16), nullable=True)
    inventory = relationship("Inventory", back_populates="hero", cascade="all, delete-orphan")
    disciplines = relationship("Discipline", secondary=hero_disciplines, back_populates="heroes")

class Discipline(Base):
    __tablename__ = "disciplines"
    id = Column(Integer, primary_key=True)
    code = Column(String(32), unique=True, nullable=False)
    label = Column(String(128), nullable=True)
    description = Column(Text, nullable=True)
    heroes = relationship("Hero", secondary=hero_disciplines, back_populates="disciplines")

class Item(Base):
    __tablename__ = "items"
    id = Column(Integer, primary_key=True)
    code = Column(String(64), unique=True)
    type = Column(String(32))  # weapon, backpack, special
    label = Column(String(128), nullable=True)
    description = Column(Text, nullable=True)

class Inventory(Base):
    __tablename__ = "inventory"
    id = Column(Integer, primary_key=True)
    hero_id = Column(Integer, ForeignKey("heroes.id"))
    item_id = Column(Integer, ForeignKey("items.id"))
    qty = Column(Integer, default=1)
    location = Column(String(16), default="backpack")
    hero = relationship("Hero", back_populates="inventory")
    item = relationship("Item")

def _normalize_dsn(dsn_or_path: str) -> str:
    d = str(dsn_or_path)
    if d.startswith("sqlite:///"):
        return d
    return f"sqlite:///{d}"

def make_engine(dsn_or_path: str):
    return create_engine(_normalize_dsn(dsn_or_path), echo=False, future=True)

def make_session(dsn_or_path: str):
    engine = make_engine(dsn_or_path)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, future=True)()
