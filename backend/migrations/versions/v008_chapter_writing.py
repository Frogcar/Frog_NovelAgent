import sqlite3

from backend.migrations.versions.v001_baseline import SYNC_COLUMNS

VERSION = 8
NAME = "chapter_writing_and_revision_review"


def apply(connection: sqlite3.Connection) -> None:
    connection.executescript(
        f"""
        CREATE TABLE IF NOT EXISTS chapter_memory_candidates (
          {SYNC_COLUMNS},
          projectId TEXT NOT NULL,
          chapterId TEXT NOT NULL,
          sourceRevisionId TEXT NOT NULL,
          kind TEXT NOT NULL CHECK(kind IN ('chapter_summary', 'timeline_event', 'character_state')),
          title TEXT NOT NULL,
          content TEXT NOT NULL DEFAULT '',
          structuredPayload TEXT NOT NULL DEFAULT '{{}}',
          status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'accepted', 'rejected')),
          acceptedTargetId TEXT,
          reviewedAt TEXT,
          FOREIGN KEY(projectId) REFERENCES projects(localId),
          FOREIGN KEY(chapterId) REFERENCES chapters(localId),
          FOREIGN KEY(sourceRevisionId) REFERENCES chapter_revisions(localId)
        );
        CREATE INDEX IF NOT EXISTS idx_chapter_memory_candidates
          ON chapter_memory_candidates(projectId, chapterId, status, createdAt);
        CREATE INDEX IF NOT EXISTS idx_chapter_revisions_chapter
          ON chapter_revisions(chapterId, revisionNumber DESC, createdAt DESC);
        """
    )
