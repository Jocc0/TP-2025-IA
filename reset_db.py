
from pathlib import Path
from sqlalchemy import create_engine
from db import Base

DB_PATH = Path("instance") / "books.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
if DB_PATH.exists():
    print("Suppression", DB_PATH)
    DB_PATH.unlink()
engine = create_engine("sqlite:///" + str(DB_PATH), future=True)
Base.metadata.create_all(engine)
print("Base recréée:", DB_PATH)
