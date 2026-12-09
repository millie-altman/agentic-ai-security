"""Local human decisions bound to immutable article revisions."""

import hashlib
import sqlite3
from contextlib import ExitStack, closing, contextmanager
from datetime import datetime, timezone

from src.ai_usage import AIUsage
from src.citations import review_citations
from src.storage import JSONStorage, StorageError


class ReviewConflict(Exception):
    """The selected revision cannot make the requested transition."""


def now():
    return datetime.now(timezone.utc).isoformat()


class ArticleReview:
    def __init__(self, storage: JSONStorage):
        self.storage = storage
        self.database = AIUsage(storage.data_directory)

    def connect(self):
        connection = self.database.connect()
        connection.row_factory = sqlite3.Row
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS article_review (
                article_id TEXT PRIMARY KEY, revision_id TEXT NOT NULL, status TEXT NOT NULL,
                approval_sha256 TEXT, published_url TEXT, published_date TEXT
            );
            CREATE UNIQUE INDEX IF NOT EXISTS unique_approved_markdown
                ON article_review(approval_sha256) WHERE approval_sha256 IS NOT NULL;
            CREATE TABLE IF NOT EXISTS article_review_history (
                id INTEGER PRIMARY KEY, article_id TEXT NOT NULL, revision_id TEXT NOT NULL,
                event TEXT NOT NULL, sha256 TEXT NOT NULL, occurred_at TEXT NOT NULL, feedback TEXT NOT NULL
            );
        """)
        return connection

    def lineage(self, draft):
        revisions = [draft]
        visited = {draft.draft_id}
        while draft.previous_id is not None:
            if draft.previous_id in visited:
                raise StorageError("Invalid article lineage.")
            draft = self.storage.load_draft(draft.previous_id)
            visited.add(draft.draft_id)
            revisions.append(draft)
        return revisions

    def active(self, connection, draft):
        article_id = str(self.lineage(draft)[-1].draft_id)
        row = connection.execute(
            "SELECT * FROM article_review WHERE article_id=?", (article_id,),
        ).fetchone()
        if row is not None and row["revision_id"] != str(draft.draft_id):
            raise ReviewConflict("This revision is superseded. Open the latest revision.")
        if row is None and any(
            self.storage.load_draft(item).previous_id == draft.draft_id
            for item in self.storage.recent_ids("drafts", limit=None) if item != draft.draft_id
        ):
            raise ReviewConflict("This revision is superseded. Open the latest revision.")
        return article_id, row

    @staticmethod
    def digest(draft):
        return hashlib.sha256(draft.markdown.encode("utf-8")).hexdigest()

    def citation_context(self, draft):
        try:
            research = self.storage.load_research(draft.research_id)
        except StorageError:
            return {
                "evidence": [], "uncertainties": [],
                "citations": {"valid": False, "needs_references": False,
                              "issues": ["Verified research evidence is unavailable."], "used": []},
            }
        return {
            "evidence": research.evidence,
            "uncertainties": [item for item in research.analysis.findings if item.category == "uncertainties"],
            "citations": review_citations(draft.markdown, research),
        }

    def require_verified_references(self, draft):
        if not self.citation_context(draft)["citations"]["valid"]:
            raise ReviewConflict("Save at least one verified inline citation and its References section before approval or publication.")

    def location(self, status, article_id):
        directory = self.storage.data_directory / "articles" / status
        path = directory / f"{article_id}.md"
        if directory.resolve() != directory or path.is_symlink():
            raise StorageError("Unexpected article output path.")
        return path

    def approved_file(self, row, draft):
        path = self.location(row["status"], row["article_id"])
        data = self.storage._read_bounded(path, 56000)
        if hashlib.sha256(data).hexdigest() != row["approval_sha256"] or data != draft.markdown.encode("utf-8"):
            raise ReviewConflict("The approved Markdown changed. Publication is blocked.")
        return path, data

    def remove_finished(self, article_id, rollback):
        path = self.location("finished", article_id)
        if path.exists():
            content = self.storage._read_bounded(path, 56000)
            path.unlink()
            rollback.callback(self.create_file, path, content)

    @staticmethod
    def create_file(path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("xb") as file:
                file.write(content)
        except FileExistsError:
            raise ReviewConflict("An article file already exists at the destination.") from None

    @contextmanager
    def transaction(self):
        with closing(self.connect()) as connection, ExitStack() as rollback:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                yield connection, rollback
            rollback.pop_all()

    def record(self, connection, article_id, draft, status, event, digest=None, feedback="", publication=None):
        connection.execute("""
            INSERT INTO article_review VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(article_id) DO UPDATE SET revision_id=excluded.revision_id, status=excluded.status,
                approval_sha256=excluded.approval_sha256, published_url=excluded.published_url,
                published_date=excluded.published_date
        """, (article_id, str(draft.draft_id), status, digest,
              str(publication.published_url) if publication and publication.published_url else None,
              publication.published_date.isoformat() if publication and publication.published_date else None))
        connection.execute(
            """INSERT INTO article_review_history (article_id, revision_id, event, sha256, occurred_at, feedback)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (article_id, str(draft.draft_id), event, self.digest(draft), now(), feedback),
        )

    def decide(self, decision):
        with self.transaction() as (connection, rollback):
            draft = self.storage.load_draft(decision.draft_id)
            article_id, row = self.active(connection, draft)
            digest = self.digest(draft)
            if digest != decision.sha256 or (row and row["status"] in {"published", "rejected"}):
                raise ReviewConflict("The review state or Markdown changed. Reload the article.")
            if decision.decision == "approve":
                if row and row["status"] == "finished":
                    raise ReviewConflict("This revision is already approved.")
                self.require_verified_references(draft)
                if connection.execute("SELECT 1 FROM article_review WHERE approval_sha256=?", (digest,)).fetchone():
                    raise ReviewConflict("This Markdown is already approved for another article.")
                path = self.location("finished", article_id)
                self.create_file(path, draft.markdown.encode("utf-8"))
                rollback.callback(path.unlink)
                self.record(connection, article_id, draft, "finished", "approved", digest, decision.feedback)
            else:
                if row and row["status"] == "finished":
                    self.remove_finished(article_id, rollback)
                self.record(connection, article_id, draft, "rejected", "rejected", feedback=decision.feedback)
        return self.detail(draft.draft_id)

    def publish(self, confirmation):
        with self.transaction() as (connection, rollback):
            draft = self.storage.load_draft(confirmation.draft_id)
            article_id, row = self.active(connection, draft)
            if not row or row["status"] != "finished" or row["approval_sha256"] != confirmation.sha256:
                raise ReviewConflict("Only the exact approved revision can be marked published.")
            source, data = self.approved_file(row, draft)
            self.require_verified_references(draft)
            destination = self.location("published", article_id)
            self.create_file(destination, data)
            rollback.callback(destination.unlink)
            source.unlink()
            rollback.callback(self.create_file, source, data)
            self.record(connection, article_id, draft, "published", "published", confirmation.sha256,
                        publication=confirmation)
        return self.detail(draft.draft_id)

    def check_revision(self, draft):
        with closing(self.connect()) as connection:
            _, row = self.active(connection, draft)
            if row and row["status"] == "published":
                raise ReviewConflict("Published articles cannot be edited.")

    def revise(self, previous, draft):
        with self.transaction() as (connection, rollback):
            article_id, row = self.active(connection, previous)
            if row and row["status"] == "published":
                raise ReviewConflict("Published articles cannot be edited.")
            if previous.markdown == draft.markdown:
                raise ReviewConflict("The Markdown has no changes to save.")
            if row and row["status"] == "finished":
                # The immutable draft remains the historical record of this approval.
                self.remove_finished(article_id, rollback)
            self.storage.save_draft(draft)
            root = self.storage.data_directory / "articles" / "drafts"
            for suffix in (".md", ".json", ".sha256"):
                rollback.callback((root / f"{draft.draft_id}{suffix}").unlink)
            self.record(connection, article_id, draft, "draft", draft.origin, feedback=draft.feedback)

    def detail(self, draft_id):
        draft = self.storage.load_draft(draft_id)
        revisions = self.lineage(draft)
        article_id = str(revisions[-1].draft_id)
        with closing(self.connect()) as connection:
            row = connection.execute("SELECT * FROM article_review WHERE article_id=?", (article_id,)).fetchone()
            history = connection.execute(
                """SELECT revision_id, event, sha256, occurred_at, feedback
                   FROM article_review_history WHERE article_id=? ORDER BY id""", (article_id,),
            ).fetchall()
        review = dict(row) if row else {"status": "draft"}
        if row and row["revision_id"] != str(draft_id):
            review = {"status": "superseded"}
        if review["status"] in {"finished", "published"}:
            review["verified"] = self.approval_valid(row, draft)
        return {
            "draft": draft, "article_id": article_id, "sha256": self.digest(draft), "review": review,
            **self.citation_context(draft),
            "revisions": [item.model_dump(exclude={"markdown"}) for item in reversed(revisions)],
            "history": [dict(item) for item in history],
        }

    def list_articles(self):
        with closing(self.connect()) as connection:
            states = {row["article_id"]: row for row in connection.execute("SELECT * FROM article_review")}
        drafts = [self.storage.load_draft(identifier) for identifier in self.storage.recent_ids("drafts", limit=None)]
        parents = {draft.previous_id for draft in drafts}
        articles = []
        for draft in drafts:
            if draft.draft_id in parents:
                continue
            article_id = str(self.lineage(draft)[-1].draft_id)
            row = states.get(article_id)
            if row and row["revision_id"] != str(draft.draft_id):
                continue
            status = row["status"] if row else "draft"
            verified = self.approval_valid(row, draft) if status in {"finished", "published"} else None
            articles.append({"draft_id": draft.draft_id, "research_id": draft.research_id,
                             "title": draft.title, "status": status, "verified": verified})
        return articles

    def approval_valid(self, row, draft):
        try:
            self.approved_file(row, draft)
            self.require_verified_references(draft)
        except (ReviewConflict, StorageError):
            return False
        return True
