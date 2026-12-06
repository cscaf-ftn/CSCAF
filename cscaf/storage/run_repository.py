from cscaf.storage.repository import Repository


class RunRepository(Repository):
    def ensure_run(self, run: dict) -> str | None:
        columns = ("run_id", "created_at", "segmentation_engine", "segmentation_model", "segmentation_revision",
                   "embedding_model", "embedding_revision", "config_hash", "code_version", "notes")
        try:
            with self._connect() as db:
                db.execute(f"INSERT OR IGNORE INTO run ({', '.join(columns)}) "
                           f"VALUES ({', '.join('?' * len(columns))})", tuple(run.get(c) for c in columns))
                db.commit()
            return run["run_id"]
        except Exception as e:
            print(f"Error saving run: {str(e)}")
            return None
