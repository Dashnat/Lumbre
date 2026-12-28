"""SQLite persistence.

One Database object owns one connection and must stay on the thread that created
it; background workers open their own (WAL mode lets them coexist).
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from lumbre.core.text import fold

SCHEMA_VERSION = 2

_SCHEMA = """
CREATE TABLE folders(
  id INTEGER PRIMARY KEY, path TEXT NOT NULL UNIQUE, added_at REAL NOT NULL, last_scan REAL);
CREATE TABLE media(
  id INTEGER PRIMARY KEY,
  path TEXT NOT NULL UNIQUE,
  folder_id INTEGER REFERENCES folders(id) ON DELETE SET NULL,
  kind TEXT NOT NULL CHECK(kind IN ('video','image')),
  name TEXT NOT NULL, ext TEXT NOT NULL, search TEXT NOT NULL,
  size INTEGER NOT NULL, mtime REAL NOT NULL, ctime REAL NOT NULL, added_at REAL NOT NULL,
  duration REAL, width INTEGER, height INTEGER, taken_at REAL, codec TEXT,
  favorite INTEGER NOT NULL DEFAULT 0,
  missing INTEGER NOT NULL DEFAULT 0,
  probed INTEGER NOT NULL DEFAULT 0);
CREATE INDEX media_kind ON media(kind, missing);
CREATE INDEX media_folder ON media(folder_id);
CREATE TABLE playback(
  media_id INTEGER PRIMARY KEY REFERENCES media(id) ON DELETE CASCADE,
  position REAL NOT NULL, duration REAL NOT NULL, updated_at REAL NOT NULL,
  finished INTEGER NOT NULL DEFAULT 0);
CREATE TABLE history(
  id INTEGER PRIMARY KEY,
  media_id INTEGER NOT NULL REFERENCES media(id) ON DELETE CASCADE,
  opened_at REAL NOT NULL);
CREATE INDEX history_time ON history(opened_at);
CREATE TABLE playlists(id INTEGER PRIMARY KEY, name TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE playlist_items(
  id INTEGER PRIMARY KEY,
  playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
  position INTEGER NOT NULL, path TEXT NOT NULL);
CREATE INDEX playlist_items_list ON playlist_items(playlist_id, position);
CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

# Version 2: audio, single imported files and chosen covers.
_UPGRADE_2 = """
CREATE TABLE media_new(
  id INTEGER PRIMARY KEY,
  path TEXT NOT NULL UNIQUE,
  folder_id INTEGER REFERENCES folders(id) ON DELETE SET NULL,
  kind TEXT NOT NULL CHECK(kind IN ('video','image','audio')),
  name TEXT NOT NULL, ext TEXT NOT NULL, search TEXT NOT NULL,
  size INTEGER NOT NULL, mtime REAL NOT NULL, ctime REAL NOT NULL, added_at REAL NOT NULL,
  duration REAL, width INTEGER, height INTEGER, taken_at REAL, codec TEXT,
  favorite INTEGER NOT NULL DEFAULT 0,
  missing INTEGER NOT NULL DEFAULT 0,
  probed INTEGER NOT NULL DEFAULT 0,
  title TEXT, artist TEXT,
  imported INTEGER NOT NULL DEFAULT 0);
INSERT INTO media_new(id, path, folder_id, kind, name, ext, search, size, mtime, ctime, added_at,
    duration, width, height, taken_at, codec, favorite, missing, probed)
  SELECT id, path, folder_id, kind, name, ext, search, size, mtime, ctime, added_at,
    duration, width, height, taken_at, codec, favorite, missing, probed FROM media;
DROP TABLE media;
ALTER TABLE media_new RENAME TO media;
CREATE INDEX media_kind ON media(kind, missing);
CREATE INDEX media_folder ON media(folder_id);
CREATE TABLE covers(
  scope TEXT NOT NULL, key TEXT NOT NULL, path TEXT NOT NULL, PRIMARY KEY(scope, key));
DELETE FROM playlist_items WHERE id NOT IN (
  SELECT MIN(id) FROM playlist_items GROUP BY playlist_id, path);
CREATE UNIQUE INDEX playlist_items_once ON playlist_items(playlist_id, path)
"""

# What the user changed for one file (speed, equalizer...). Added without raising the
# schema version, so that an older Lumbre can still open the same database.
_FILE_PREFS = """
CREATE TABLE IF NOT EXISTS file_prefs(
  media_id INTEGER PRIMARY KEY REFERENCES media(id) ON DELETE CASCADE,
  data TEXT NOT NULL)
"""

_SELECT = """
SELECT m.*, p.position AS position, p.finished AS finished, p.updated_at AS played_at
FROM media m LEFT JOIN playback p ON p.media_id = m.id
"""

SORTS = {
    "name": "m.search",
    "date": "COALESCE(m.taken_at, m.mtime)",
    "size": "m.size",
    "resolution": "COALESCE(m.width * m.height, 0)",
    "duration": "COALESCE(m.duration, 0)",
}


def _like(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class Database:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self.conn = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        for attempt in range(100):
            try:
                self.conn.execute("PRAGMA journal_mode=WAL")
                self.conn.execute("PRAGMA synchronous=NORMAL")
                self.conn.execute("PRAGMA foreign_keys=ON")
                self._migrate()
                self.conn.execute(_FILE_PREFS)
                break
            except sqlite3.OperationalError as exc:
                # another copy of the app is creating the file right now
                if "locked" not in str(exc) or attempt == 99:
                    self.conn.close()
                    raise
                time.sleep(0.05)
            except Exception:
                self.conn.close()
                raise

    def _migrate(self) -> None:
        if self.conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION:
            return
        # Rebuilding a table with foreign keys on would cascade-delete history and
        # positions; the pragma only works outside a transaction.
        self.conn.execute("PRAGMA foreign_keys=OFF")
        self.conn.execute("BEGIN IMMEDIATE")  # one creator at a time
        try:
            version = self.conn.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError("La base de datos es de una versión más reciente de Lumbre.")
            scripts = ([_SCHEMA] if version == 0 else []) + ([_UPGRADE_2] if version < 2 else [])
            for script in scripts:
                for statement in script.split(";"):
                    if statement.strip():
                        self.conn.execute(statement)
            if scripts:
                if self.conn.execute("PRAGMA foreign_key_check").fetchone():
                    raise sqlite3.DatabaseError("la actualización dejó referencias rotas")
                self.conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
            self.conn.execute("COMMIT")
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        finally:
            self.conn.execute("PRAGMA foreign_keys=ON")

    def close(self) -> None:
        self.conn.close()

    def _rows(self, sql: str, args: Iterable[Any] = ()) -> list[dict]:
        return [dict(row) for row in self.conn.execute(sql, tuple(args))]

    # ----- settings ---------------------------------------------------------
    def all_settings(self) -> dict[str, str]:
        return {r["key"]: r["value"] for r in self.conn.execute("SELECT * FROM settings")}

    def set_setting(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )

    # ----- what was changed for one file -------------------------------------
    def file_prefs(self, media_id: int) -> dict:
        row = self.conn.execute(
            "SELECT data FROM file_prefs WHERE media_id=?", (media_id,)).fetchone()
        try:
            data = json.loads(row[0]) if row else {}
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def set_file_prefs(self, media_id: int, data: dict) -> None:
        if not data:
            self.conn.execute("DELETE FROM file_prefs WHERE media_id=?", (media_id,))
            return
        self.conn.execute(  # the row may have been removed while the file was open
            "INSERT INTO file_prefs SELECT ?,? WHERE EXISTS(SELECT 1 FROM media WHERE id=?)"
            " ON CONFLICT(media_id) DO UPDATE SET data=excluded.data",
            (media_id, json.dumps(data), media_id))

    # ----- folders ----------------------------------------------------------
    def folders(self) -> list[dict]:
        return self._rows(
            "SELECT f.*, (SELECT COUNT(*) FROM media m WHERE m.folder_id=f.id AND m.missing=0)"
            " AS count FROM folders f ORDER BY f.path"
        )

    def add_folder(self, path: str) -> int:
        """Register a folder. Folders nested inside the new one are merged into it."""
        new = Path(path)
        children = []
        for folder in self.folders():
            current = Path(folder["path"])
            if new == current or current in new.parents:
                raise ValueError(f"La carpeta ya está en la biblioteca ({current}).")
            if new in current.parents:
                children.append(folder["id"])
        folder_id = self.conn.execute(
            "INSERT INTO folders(path, added_at) VALUES(?,?)", (str(new), time.time())
        ).lastrowid
        for child in children:
            self.conn.execute("UPDATE media SET folder_id=? WHERE folder_id=?", (folder_id, child))
            self.conn.execute("DELETE FROM folders WHERE id=?", (child,))
        return folder_id

    def remove_folder(self, folder_id: int) -> None:
        """Forget a folder. Files on disk are never touched.

        Favourites, history and playlist positions are kept; other index rows go.
        """
        with self.transaction():
            self.conn.execute(
                "DELETE FROM media WHERE folder_id=? AND favorite=0 AND imported=0"
                " AND id NOT IN (SELECT media_id FROM playback)"
                " AND id NOT IN (SELECT media_id FROM file_prefs)"
                " AND id NOT IN (SELECT media_id FROM history)",
                (folder_id,),
            )
            self.conn.execute("DELETE FROM folders WHERE id=?", (folder_id,))

    def mark_scanned(self, folder_id: int) -> None:
        self.conn.execute("UPDATE folders SET last_scan=? WHERE id=?", (time.time(), folder_id))

    def transaction(self) -> "_Transaction":
        return _Transaction(self.conn)

    # ----- media ------------------------------------------------------------
    def upsert_media(
        self, path: str, kind: str, size: int, mtime: float, ctime: float,
        folder_id: int | None = None,
    ) -> int:
        """Insert or refresh a file. Changed files are probed again."""
        p = Path(path)
        row = self.conn.execute(
            "INSERT INTO media(path, folder_id, kind, name, ext, search, size, mtime, ctime,"
            " added_at) VALUES(?,?,?,?,?,?,?,?,?,?)"
            " ON CONFLICT(path) DO UPDATE SET"
            "  folder_id=COALESCE(excluded.folder_id, media.folder_id),"
            "  probed=CASE WHEN media.size=excluded.size AND media.mtime=excluded.mtime"
            "         THEN media.probed ELSE 0 END,"
            "  size=excluded.size, mtime=excluded.mtime, ctime=excluded.ctime, missing=0"
            " RETURNING id",
            (str(p), folder_id, kind, p.name, p.suffix.lower().lstrip("."), fold(p.name),
             size, mtime, ctime, time.time()),
        ).fetchone()
        return row[0]

    def folder_index(self, folder_id: int) -> dict[str, tuple[int, int, float, int]]:
        """path -> (id, size, mtime, missing) for one folder."""
        cur = self.conn.execute(
            "SELECT path, id, size, mtime, missing FROM media WHERE folder_id=?", (folder_id,)
        )
        return {r[0]: (r[1], r[2], r[3], r[4]) for r in cur}

    def set_missing(self, ids: Iterable[int], missing: bool = True) -> None:
        self.conn.executemany(
            "UPDATE media SET missing=? WHERE id=?", [(int(missing), i) for i in ids]
        )

    def set_probe(self, media_id: int, **fields: Any) -> None:
        allowed = {"duration", "width", "height", "taken_at", "codec", "title", "artist"}
        data = {k: v for k, v in fields.items() if k in allowed}
        columns = "".join(f", {k}=?" for k in data)
        self.conn.execute(
            f"UPDATE media SET probed=1{columns} WHERE id=?", (*data.values(), media_id)
        )
        if data.get("title") or data.get("artist"):
            self._index_search(media_id)

    def _index_search(self, media_id: int) -> None:
        """Find songs by title and artist as well as by file name."""
        row = self.conn.execute(
            "SELECT name, title, artist FROM media WHERE id=?", (media_id,)).fetchone()
        if row:
            self.conn.execute("UPDATE media SET search=? WHERE id=?",
                              (fold(" ".join(v for v in row if v)), media_id))

    def unprobed(self, limit: int = 100000) -> list[dict]:
        return self._rows(_SELECT + " WHERE m.probed=0 AND m.missing=0 LIMIT ?", (limit,))

    def set_imported(self, media_id: int, value: bool = True) -> None:
        """A single file the user added to the library without its folder."""
        self.conn.execute("UPDATE media SET imported=? WHERE id=?", (int(value), media_id))

    def imported_files(self) -> list[dict]:
        return self._rows("SELECT id, path, missing FROM media WHERE imported=1")

    def albums(self, kind: str, text: str = "") -> list[dict]:
        """Every folder that directly holds library files of this kind."""
        found: dict[str, dict] = {}
        for row in self.query(kind=kind, sort="name"):
            directory = os.path.dirname(row["path"])
            album = found.get(directory)
            if album is None:
                album = found[directory] = {"path": directory, "count": 0, "first": row,
                                            "name": os.path.basename(directory) or directory}
            album["count"] += 1
        words = fold(text).split()
        return sorted((a for a in found.values() if all(w in fold(a["name"]) for w in words)),
                      key=lambda a: (fold(a["name"]), a["path"]))

    def directories(self) -> list[str]:
        """Every folder that directly holds an indexed file."""
        cur = self.conn.execute("SELECT path FROM media WHERE missing=0")
        return list(dict.fromkeys(os.path.dirname(row[0]) for row in cur))

    def get(self, media_id: int) -> dict | None:
        rows = self._rows(_SELECT + " WHERE m.id=?", (media_id,))
        return rows[0] if rows else None

    def get_by_path(self, path: str) -> dict | None:
        rows = self._rows(_SELECT + " WHERE m.path=?", (str(path),))
        return rows[0] if rows else None

    def query(
        self, *, kind: str | None = None, text: str = "", favorites: bool = False,
        ext: str = "", since: float | None = None, directory: str | None = None,
        library_only: bool = True, sort: str = "name", descending: bool = False,
        limit: int = -1,
    ) -> list[dict]:
        """`kind` is one kind, or several separated by commas."""
        where, args = ["m.missing=0"], []
        if kind:
            kinds = kind.split(",")
            where.append(f"m.kind IN ({','.join('?' * len(kinds))})")
            args += kinds
        for word in fold(text).split():
            where.append("m.search LIKE ? ESCAPE '\\'")
            args.append(_like(word))
        if favorites:
            where.append("m.favorite=1")
        elif library_only and directory is None:
            where.append("(m.folder_id IS NOT NULL OR m.imported=1)")
        if ext:
            where.append("m.ext=?")
            args.append(ext.lower().lstrip("."))
        if since is not None:
            where.append("COALESCE(m.taken_at, m.mtime) >= ?")
            args.append(since)
        if directory is not None:
            sep = os.sep  # a backslash is an ordinary character outside Windows
            prefix = directory.rstrip(sep) + sep
            # direct children only
            where.append("substr(m.path, 1, ?)=? AND instr(substr(m.path, ?), ?)=0")
            args += [len(prefix), prefix, len(prefix) + 1, sep]
        order = SORTS.get(sort, SORTS["name"])
        direction = "DESC" if descending else "ASC"
        sql = f"{_SELECT} WHERE {' AND '.join(where)} ORDER BY {order} {direction}, m.id LIMIT ?"
        return self._rows(sql, (*args, limit))

    def extensions(self, kind: str | None = None) -> list[str]:
        sql = "SELECT DISTINCT ext FROM media WHERE missing=0"
        args: tuple = ()
        if kind:
            sql += " AND kind=?"
            args = (kind,)
        return [r[0] for r in self.conn.execute(sql + " ORDER BY ext", args)]

    def set_favorite(self, media_id: int, value: bool) -> None:
        self.conn.execute("UPDATE media SET favorite=? WHERE id=?", (int(value), media_id))

    def rename_media(self, old: str, new: str) -> None:
        p = Path(new)
        with self.transaction():
            # A leftover row for the destination (e.g. a missing file) gives way.
            self.conn.execute("DELETE FROM media WHERE path=?", (str(p),))
            row = self.conn.execute("SELECT id, folder_id FROM media WHERE path=?", (old,)).fetchone()
            if row:
                folder_id = None
                for folder in self.folders():
                    if Path(folder["path"]) in p.parents:
                        folder_id = folder["id"]
                self.conn.execute(
                    "UPDATE media SET path=?, name=?, ext=?, search=?, folder_id=?, missing=0"
                    " WHERE id=?",
                    (str(p), p.name, p.suffix.lower().lstrip("."), fold(p.name), folder_id, row[0]),
                )
                self._index_search(row[0])
            # a list that already has the new path keeps a single entry
            self.conn.execute(
                "DELETE FROM playlist_items WHERE path=? AND playlist_id IN"
                " (SELECT playlist_id FROM playlist_items WHERE path=?)", (old, str(p)))
            self.conn.execute("UPDATE playlist_items SET path=? WHERE path=?", (str(p), old))
            self.conn.execute("UPDATE covers SET path=? WHERE path=?", (str(p), old))
            self.conn.execute("UPDATE OR REPLACE covers SET key=? WHERE scope='media' AND key=?",
                              (str(p), old))

    def delete_media(self, path: str) -> None:
        self.conn.execute("DELETE FROM media WHERE path=?", (path,))

    # ----- playback and history --------------------------------------------
    def save_position(self, media_id: int, position: float, duration: float) -> None:
        finished = duration > 0 and position >= duration * 0.95
        self.conn.execute(
            # the row may have been removed while the file was still open
            "INSERT INTO playback SELECT ?,?,?,?,? WHERE EXISTS(SELECT 1 FROM media WHERE id=?)"
            " ON CONFLICT(media_id) DO UPDATE SET"
            " position=excluded.position, duration=excluded.duration,"
            " updated_at=excluded.updated_at, finished=excluded.finished",
            (media_id, position, duration, time.time(), int(finished), media_id),
        )

    def resume_position(self, media_id: int) -> float:
        row = self.conn.execute(
            "SELECT position, finished FROM playback WHERE media_id=?", (media_id,)
        ).fetchone()
        return row[0] if row and not row[1] and row[0] > 5 else 0.0

    def continue_watching(self, limit: int = 12) -> list[dict]:
        return self._rows(
            _SELECT + " WHERE m.missing=0 AND m.kind='video' AND p.finished=0 AND p.position>5"
            " ORDER BY p.updated_at DESC LIMIT ?", (limit,))

    def add_history(self, media_id: int) -> None:
        now = time.time()
        with self.transaction():
            # Reopening within a minute updates the entry instead of adding noise.
            self.conn.execute(
                "DELETE FROM history WHERE media_id=? AND opened_at>?", (media_id, now - 60))
            self.conn.execute(
                "INSERT INTO history(media_id, opened_at) VALUES(?,?)", (media_id, now))

    def history(self, limit: int = 500) -> list[dict]:
        return self._rows(
            "SELECT m.*, p.position, p.finished, h.opened_at AS opened_at FROM history h"
            " JOIN media m ON m.id=h.media_id LEFT JOIN playback p ON p.media_id=m.id"
            " WHERE m.missing=0 ORDER BY h.opened_at DESC LIMIT ?", (limit,))

    def recent(self, kind: str | None = None, limit: int = 24) -> list[dict]:
        where = " AND m.kind=?" if kind else ""
        args: tuple = (kind, limit) if kind else (limit,)
        return self._rows(
            _SELECT + " JOIN (SELECT media_id, MAX(opened_at) AS last FROM history"
            " GROUP BY media_id) h ON h.media_id=m.id WHERE m.missing=0" + where
            + " ORDER BY h.last DESC LIMIT ?", args)

    def clear_history(self) -> None:
        with self.transaction():
            self.conn.execute("DELETE FROM history")
            self.conn.execute("DELETE FROM playback")

    # ----- playlists --------------------------------------------------------
    def playlists(self, text: str = "") -> list[dict]:
        rows = self._rows(
            "SELECT p.*, (SELECT COUNT(*) FROM playlist_items i WHERE i.playlist_id=p.id)"
            " AS count FROM playlists p ORDER BY p.name COLLATE NOCASE")
        return [r for r in rows if fold(text) in fold(r["name"])]

    def create_playlist(self, name: str) -> int:
        name = name.strip()
        if not name:
            raise ValueError("La lista necesita un nombre.")
        return self.conn.execute(
            "INSERT INTO playlists(name, created_at) VALUES(?,?)", (name, time.time())).lastrowid

    def rename_playlist(self, playlist_id: int, name: str) -> None:
        if not name.strip():
            raise ValueError("La lista necesita un nombre.")
        self.conn.execute("UPDATE playlists SET name=? WHERE id=?", (name.strip(), playlist_id))

    def delete_playlist(self, playlist_id: int) -> None:
        self.conn.execute("DELETE FROM playlists WHERE id=?", (playlist_id,))
        self.set_cover("playlist", str(playlist_id), None)

    # ----- covers chosen by the user ----------------------------------------
    def cover(self, scope: str, key: str) -> str | None:
        row = self.conn.execute(
            "SELECT path FROM covers WHERE scope=? AND key=?", (scope, key)).fetchone()
        return row[0] if row else None

    def covers(self, scope: str) -> dict[str, str]:
        return dict(self.conn.execute("SELECT key, path FROM covers WHERE scope=?", (scope,)))

    def find_by_name(self, name: str) -> str | None:
        """A library file with exactly this name, wherever it is."""
        for row in self.conn.execute(
                "SELECT path FROM media WHERE name=? AND missing=0 ORDER BY path", (name,)):
            if os.path.isfile(row[0]):
                return row[0]
        return None

    def set_cover(self, scope: str, key: str, path: str | None) -> None:
        if path is None:
            self.conn.execute("DELETE FROM covers WHERE scope=? AND key=?", (scope, key))
        else:
            self.conn.execute("INSERT OR REPLACE INTO covers VALUES(?,?,?)", (scope, key, path))

    def playlist_paths(self, playlist_id: int) -> list[str]:
        return [r[0] for r in self.conn.execute(
            "SELECT path FROM playlist_items WHERE playlist_id=? ORDER BY position", (playlist_id,))]

    def set_playlist_paths(self, playlist_id: int, paths: list[str]) -> None:
        with self.transaction():
            self.conn.execute("DELETE FROM playlist_items WHERE playlist_id=?", (playlist_id,))
            self.conn.executemany(
                "INSERT INTO playlist_items(playlist_id, position, path) VALUES(?,?,?)",
                [(playlist_id, i, p) for i, p in enumerate(dict.fromkeys(paths))])


class _Transaction:
    """Re-entrant transaction for an autocommit connection (uses savepoints)."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def __enter__(self) -> None:
        self.nested = self.conn.in_transaction
        self.conn.execute("SAVEPOINT lumbre" if self.nested else "BEGIN IMMEDIATE")

    def __exit__(self, exc_type, *_: object) -> None:
        if self.nested:
            if exc_type:
                self.conn.execute("ROLLBACK TO lumbre")
            self.conn.execute("RELEASE lumbre")
        else:
            self.conn.execute("ROLLBACK" if exc_type else "COMMIT")


def open_or_recover(path: str | Path) -> tuple[Database, Path | None]:
    """Open the database; a damaged one is set aside, never deleted.

    Returns the database and, if that happened, where the old file went.
    """
    path = Path(path)
    # A second SQLite file works as a lock between copies of the app: it behaves
    # the same on every system and is released if the process dies.
    lock = sqlite3.connect(f"{path}.lock", timeout=30, isolation_level=None)
    try:
        lock.execute("BEGIN EXCLUSIVE")
        return _open_or_recover(path)
    finally:
        lock.close()


def _open_or_recover(path: Path) -> tuple[Database, Path | None]:
    try:
        database = Database(path)
        try:
            database.all_settings()
            database.folders()
        except Exception:
            database.close()
            raise
        return database, None
    except sqlite3.DatabaseError as exc:
        if isinstance(exc, sqlite3.OperationalError):
            raise  # locked, read-only disk...: the file itself may be fine
    stem = f"{path.name}.danada-{time.strftime('%Y%m%d-%H%M%S')}"
    backup, number = path.with_name(stem), 2
    while backup.exists():
        backup, number = path.with_name(f"{stem}-{number}"), number + 1
    path.rename(backup)
    for suffix in ("-wal", "-shm"):
        extra = path.with_name(path.name + suffix)
        if extra.exists():
            extra.replace(backup.with_name(backup.name + suffix))
    return Database(path), backup
