from cscaf.storage.repository import Repository


class CountryRepository(Repository):
    def save_countries(self, countries: list[dict]) -> int | None:
        try:
            with self._connect() as db:
                before = db.execute('SELECT COUNT(*) FROM country').fetchone()[0]
                db.executemany('INSERT INTO country (name, is_eu, is_efta) SELECT ?, ?, ? '
                               'WHERE NOT EXISTS (SELECT 1 FROM country WHERE name = ?)',
                               [(c["name"], int(c["is_eu"]), int(c["is_efta"]), c["name"]) for c in countries])
                db.commit()
                return db.execute('SELECT COUNT(*) FROM country').fetchone()[0] - before
        except Exception as e:
            print(f"Error saving the countries: {str(e)}")
            return None

    def country_id(self, name: str) -> int | None:
        try:
            with self._connect() as db:
                row = db.execute('SELECT id FROM country WHERE name = ?', (name,)).fetchone()
                return row[0] if row else None
        except Exception as e:
            print(f"Error reading country {name}: {str(e)}")
            return None

    def countries(self) -> list[tuple[int, str, bool]] | None:
        try:
            with self._connect() as db:
                return [(row[0], row[1], bool(row[2]))
                        for row in db.execute('SELECT id, name, is_eu FROM country ORDER BY id')]
        except Exception as e:
            print(f"Error reading countries: {str(e)}")
            return None
