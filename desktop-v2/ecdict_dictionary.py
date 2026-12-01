"""Offline ECDICT fallback dictionary for Notch CN Companion.

The Notch-specific glossary remains the primary source. ECDICT is only used
for general English lookups and is downloaded on first use.
"""
import csv
import os
import sqlite3
import tempfile
import urllib.request
from pathlib import Path

ECDICT_URL = "https://raw.githubusercontent.com/skywind3000/ECDICT/master/ecdict.mini.csv"
USER_DATA = "user_data"
CSV_FILE = "ecdict.mini.csv"
DB_FILE = "ecdict.sqlite3"


class ECDict:
    def __init__(self, base_dir, status_callback=None):
        self.data_dir = Path(base_dir) / USER_DATA
        self.csv_path = self.data_dir / CSV_FILE
        self.db_path = self.data_dir / DB_FILE
        self.status_callback = status_callback or (lambda _message: None)
        self.connection = None

    def _status(self, message):
        try:
            self.status_callback(message)
        except Exception:
            pass

    def prepare(self):
        """Download the compact dataset if needed and build a local SQLite index."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if not self.csv_path.exists() or self.csv_path.stat().st_size < 1000:
            self._download()
        if (not self.db_path.exists()
                or self.db_path.stat().st_mtime < self.csv_path.stat().st_mtime):
            self._build_index()
        self._connect()
        count = self.connection.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
        self._status(f"通用英汉词典已就绪：ECDICT {count:,} 条 · 离线可用")

    def _download(self):
        self._status("正在下载 ECDICT 通用英汉词库（首次使用需要联网）……")
        fd, temp_name = tempfile.mkstemp(prefix="ecdict_", suffix=".csv", dir=str(self.data_dir))
        os.close(fd)
        try:
            request = urllib.request.Request(
                ECDICT_URL,
                headers={"User-Agent": "Notch-CN-Companion/2.2"}
            )
            with urllib.request.urlopen(request, timeout=90) as response, open(temp_name, "wb") as out:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
            with open(temp_name, "r", encoding="utf-8-sig", newline="") as source:
                header = next(csv.reader(source), [])
            if not {"word", "translation"}.issubset(set(header)):
                raise RuntimeError("ECDICT CSV 格式校验失败")
            os.replace(temp_name, self.csv_path)
        except Exception:
            try:
                os.remove(temp_name)
            except OSError:
                pass
            raise

    def _build_index(self):
        self._status("正在建立 ECDICT 本地索引，完成后即可离线查询……")
        temp_db = self.db_path.with_suffix(".tmp")
        try:
            if temp_db.exists():
                temp_db.unlink()
            db = sqlite3.connect(str(temp_db))
            db.execute("""
                CREATE TABLE entries (
                    word TEXT PRIMARY KEY COLLATE NOCASE,
                    phonetic TEXT,
                    translation TEXT,
                    pos TEXT,
                    definition TEXT
                )
            """)
            db.execute("CREATE INDEX idx_entries_word ON entries(word COLLATE NOCASE)")
            batch = []
            with self.csv_path.open("r", encoding="utf-8-sig", newline="") as source:
                reader = csv.DictReader(source)
                for row in reader:
                    word = (row.get("word") or "").strip()
                    if not word:
                        continue
                    batch.append((
                        word,
                        (row.get("phonetic") or "").strip(),
                        (row.get("translation") or "").strip(),
                        (row.get("pos") or "").strip(),
                        (row.get("definition") or "").strip(),
                    ))
                    if len(batch) >= 3000:
                        db.executemany("INSERT OR REPLACE INTO entries VALUES (?,?,?,?,?)", batch)
                        batch.clear()
            if batch:
                db.executemany("INSERT OR REPLACE INTO entries VALUES (?,?,?,?,?)", batch)
            db.commit()
            db.close()
            os.replace(temp_db, self.db_path)
        except Exception:
            try:
                if temp_db.exists():
                    temp_db.unlink()
            except OSError:
                pass
            raise

    def _connect(self):
        if self.connection is None:
            self.connection = sqlite3.connect(str(self.db_path), check_same_thread=False)
            self.connection.row_factory = sqlite3.Row

    def search(self, query, limit=35):
        if not query or self.connection is None:
            return []
        q = query.strip()
        if not q:
            return []
        like = "%" + q.replace("%", "\\%").replace("_", "\\_") + "%"
        prefix = q.replace("%", "\\%").replace("_", "\\_") + "%"
        rows = self.connection.execute("""
            SELECT word, phonetic, translation, pos, definition
            FROM entries
            WHERE word LIKE ? ESCAPE '\\' COLLATE NOCASE
               OR translation LIKE ? ESCAPE '\\' COLLATE NOCASE
               OR definition LIKE ? ESCAPE '\\' COLLATE NOCASE
            ORDER BY CASE WHEN word = ? COLLATE NOCASE THEN 0
                          WHEN word LIKE ? ESCAPE '\\' COLLATE NOCASE THEN 1
                          ELSE 2 END,
                     length(word), word
            LIMIT ?
        """, (prefix, like, like, q, prefix, int(limit))).fetchall()
        results = []
        for row in rows:
            description = " · ".join(x for x in (
                row["phonetic"],
                row["pos"],
                row["definition"]
            ) if x)
            results.append({
                "module": "通用词典 · ECDICT",
                "english": row["word"],
                "chinese": row["translation"] or "暂无中文释义",
                "description": description or "通用英汉词条",
            })
        return results

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None
