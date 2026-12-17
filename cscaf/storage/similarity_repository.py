import json

import numpy as np

from cscaf.storage.repository import Repository


class SimilarityRepository(Repository):
    def best_curriculum_matches(self, run_id: str, limit: int = 5) -> list[tuple] | None:
        try:
            with self._connect() as db:
                return db.execute('''
                    SELECT t.similarity_score, t.curriculum_key, t.curriculum_syllabus, r.sentence, c.sentence
                    FROM curriculum_rf_similarity_top_1 t
                        JOIN rf_sentence r ON r.id = t.rf_sentence_id
                        JOIN curriculum_sentence c ON c.id = t.curriculum_sentence_id
                    WHERE t.run_id = ? AND t.is_primary = 1
                    ORDER BY t.similarity_score DESC
                    LIMIT ?
                ''', (run_id, limit)).fetchall()
        except Exception as e:
            print(f"Error reading the best curriculum matches: {str(e)}")
            return None

    def count_curriculum_similarities(self, curriculum_id: int, run_id: str) -> int | None:
        try:
            with self._connect() as db:
                return db.execute('SELECT COUNT(*) FROM curriculum_rf_similarity_all '
                                  'WHERE curriculum_id = ? AND run_id = ?', (curriculum_id, run_id)).fetchone()[0]
        except Exception as e:
            print(f"Error counting curriculum_rf_similarity_all of curriculum {curriculum_id}: {str(e)}")
            return None

    def save_curriculum_similarities(self, rows: list[tuple]) -> int | None:
        try:
            with self._connect() as db:
                db.executemany(
                    'INSERT INTO curriculum_rf_similarity_all (run_id, rf_sentence_id, curriculum_sentence_id, '
                    'similarity_score, curriculum_id, curriculum_key, syllabus_id, curriculum_syllabus) '
                    'VALUES (?, ?, ?, ?, ?, ?, ?, ?)', rows)
                db.commit()
            return len(rows)
        except Exception as e:
            print(f"Error saving curriculum_rf_similarity_all: {str(e)}")
            return None

    def refresh_curriculum_best_matches(self, run_id: str) -> int | None:
        try:
            with self._connect() as db:
                db.execute('DELETE FROM curriculum_rf_similarity_top_1 WHERE run_id = ?', (run_id,))
                db.execute('''
                    WITH ranked AS (
                        SELECT a.*, cs.sentence AS sentence_text,
                               ROW_NUMBER() OVER (PARTITION BY a.curriculum_id, a.rf_sentence_id
                                                  ORDER BY a.similarity_score DESC, a.curriculum_sentence_id) AS rank
                        FROM curriculum_rf_similarity_all a
                            JOIN curriculum_sentence cs ON cs.id = a.curriculum_sentence_id
                        WHERE a.run_id = ?
                    ),
                    best AS (
                        SELECT curriculum_id, rf_sentence_id, sentence_text FROM ranked WHERE rank = 1
                    )
                    INSERT INTO curriculum_rf_similarity_top_1 (run_id, rf_sentence_id, curriculum_sentence_id,
                                                                similarity_score, curriculum_id, curriculum_key,
                                                                syllabus_id, curriculum_syllabus, is_primary)
                    SELECT r.run_id, r.rf_sentence_id, r.curriculum_sentence_id, r.similarity_score,
                           r.curriculum_id, r.curriculum_key, r.syllabus_id, r.curriculum_syllabus,
                           CASE WHEN r.rank = 1 THEN 1 ELSE 0 END
                    FROM ranked r
                        JOIN best b ON b.curriculum_id = r.curriculum_id
                                   AND b.rf_sentence_id = r.rf_sentence_id
                                   AND b.sentence_text = r.sentence_text
                    ORDER BY r.curriculum_id, r.rf_sentence_id, r.rank
                ''', (run_id,))
                db.commit()
                return db.execute('SELECT COUNT(*) FROM curriculum_rf_similarity_top_1 WHERE run_id = ?',
                                  (run_id,)).fetchone()[0]
        except Exception as e:
            print(f"Error refreshing curriculum_rf_similarity_top_1: {str(e)}")
            return None

    def check_curriculum_best_matches(self, run_id: str) -> dict | None:
        try:
            with self._connect() as db:
                pairs_in_all = db.execute('SELECT COUNT(*) FROM (SELECT DISTINCT curriculum_id, rf_sentence_id '
                                          'FROM curriculum_rf_similarity_all WHERE run_id = ?)',
                                          (run_id,)).fetchone()[0]
                primary_rows = db.execute('SELECT COUNT(*) FROM curriculum_rf_similarity_top_1 '
                                          'WHERE run_id = ? AND is_primary = 1', (run_id,)).fetchone()[0]
                primary_not_max = db.execute('''
                    SELECT COUNT(*) FROM curriculum_rf_similarity_top_1 t
                        JOIN (SELECT curriculum_id, rf_sentence_id, MAX(similarity_score) AS best
                              FROM curriculum_rf_similarity_all WHERE run_id = ?
                              GROUP BY curriculum_id, rf_sentence_id) m
                          ON m.curriculum_id = t.curriculum_id AND m.rf_sentence_id = t.rf_sentence_id
                    WHERE t.run_id = ? AND t.is_primary = 1 AND t.similarity_score <> m.best
                ''', (run_id, run_id)).fetchone()[0]
                other_text = db.execute('''
                    SELECT COUNT(*) FROM curriculum_rf_similarity_top_1 t
                        JOIN curriculum_rf_similarity_top_1 p
                          ON p.run_id = t.run_id AND p.curriculum_id = t.curriculum_id
                         AND p.rf_sentence_id = t.rf_sentence_id AND p.is_primary = 1
                        JOIN curriculum_sentence ts ON ts.id = t.curriculum_sentence_id
                        JOIN curriculum_sentence ps ON ps.id = p.curriculum_sentence_id
                    WHERE t.run_id = ? AND ts.sentence <> ps.sentence
                ''', (run_id,)).fetchone()[0]
                rows = db.execute('SELECT COUNT(*) FROM curriculum_rf_similarity_top_1 WHERE run_id = ?',
                                  (run_id,)).fetchone()[0]
                return {"pairs_in_all": pairs_in_all, "primary_rows": primary_rows,
                        "primary_not_max": primary_not_max, "other_text": other_text, "rows": rows}
        except Exception as e:
            print(f"Error checking curriculum_rf_similarity_top_1: {str(e)}")
            return None

    def refresh_course_best_matches(self, run_id: str) -> int | None:
        try:
            with self._connect() as db:
                db.execute('DELETE FROM curriculum_syllabus_rf_top_1 WHERE run_id = ?', (run_id,))
                db.execute('''
                    INSERT INTO curriculum_syllabus_rf_top_1 (run_id, rf_sentence_id, curriculum_sentence_id,
                        similarity_score, curriculum_id, curriculum_key, syllabus_id, curriculum_syllabus)
                    SELECT ?, r.rf_sentence_id, r.curriculum_sentence_id, r.similarity_score, r.curriculum_id,
                           r.curriculum_key, r.syllabus_id, r.curriculum_syllabus
                    FROM (
                        SELECT a.rf_sentence_id, a.curriculum_sentence_id, a.similarity_score, a.curriculum_id,
                               a.curriculum_key, a.syllabus_id, a.curriculum_syllabus,
                               ROW_NUMBER() OVER (PARTITION BY a.syllabus_id, a.rf_sentence_id
                                                  ORDER BY a.similarity_score DESC,
                                                           a.curriculum_sentence_id) AS rank
                        FROM curriculum_rf_similarity_all a
                        WHERE a.run_id = ?
                    ) r
                    WHERE r.rank = 1
                ''', (run_id, run_id))
                db.commit()
                return db.execute('SELECT COUNT(*) FROM curriculum_syllabus_rf_top_1 WHERE run_id = ?',
                                  (run_id,)).fetchone()[0]
        except Exception as e:
            print(f"Error refreshing curriculum_syllabus_rf_top_1: {str(e)}")
            return None

    def curriculum_item_scores(self, run_id: str, curriculum_keys: list[str] | None = None) -> list[tuple] | None:
        try:
            with self._connect() as db:
                query = ('SELECT t.curriculum_key, c.country, t.rf_sentence_id, t.similarity_score '
                         'FROM curriculum_rf_similarity_top_1 t JOIN curriculum c ON c.id = t.curriculum_id '
                         'WHERE t.run_id = ? AND t.is_primary = 1')
                arguments = [run_id]
                if curriculum_keys is not None:
                    query += ' AND t.curriculum_key IN (SELECT value FROM json_each(?))'
                    arguments.append(json.dumps(list(curriculum_keys)))
                return db.execute(query + ' ORDER BY t.curriculum_key, t.rf_sentence_id', arguments).fetchall()
        except Exception as e:
            print(f"Error reading the curriculum item scores: {str(e)}")
            return None

    def curriculum_sentence_scores(self, run_id: str) -> list[tuple] | None:
        try:
            with self._connect() as db:
                return db.execute('SELECT curriculum_key, curriculum_sentence_id, rf_sentence_id, similarity_score '
                                  'FROM curriculum_rf_similarity_all WHERE run_id = ?', (run_id,)).fetchall()
        except Exception as e:
            print(f"Error reading the curriculum sentence scores: {str(e)}")
            return None

    def course_item_scores(self, run_id: str, curriculum_keys: list[str] | None = None) -> list[tuple] | None:
        try:
            with self._connect() as db:
                query = ('SELECT curriculum_key, syllabus_id, curriculum_syllabus, rf_sentence_id, similarity_score '
                         'FROM curriculum_syllabus_rf_top_1 WHERE run_id = ?')
                arguments = [run_id]
                if curriculum_keys is not None:
                    query += ' AND curriculum_key IN (SELECT value FROM json_each(?))'
                    arguments.append(json.dumps(list(curriculum_keys)))
                return db.execute(query + ' ORDER BY curriculum_key, syllabus_id, rf_sentence_id',
                                  arguments).fetchall()
        except Exception as e:
            print(f"Error reading the syllabus item scores: {str(e)}")
            return None

    def advertisement_item_scores(self, run_id: str, countries: list[str] | None = None,
                                           date_from: str | None = None, date_to: str | None = None) \
            -> tuple[int, list[tuple]] | None:
        try:
            ad_conditions, ad_arguments = [], []
            if countries is not None:
                ad_conditions.append('ja.country IN (SELECT value FROM json_each(?))')
                ad_arguments.append(json.dumps(list(countries)))
            if date_from is not None:
                ad_conditions.append('ja.date_posted >= ?')
                ad_arguments.append(date_from)
            if date_to is not None:
                ad_conditions.append('ja.date_posted <= ?')
                ad_arguments.append(date_to)
            in_corpus = ('EXISTS (SELECT 1 FROM job_advertisement_sentence s '
                         'WHERE s.run_id = ? AND s.job_advertisement_id = ja.id)')
            count_where = ' AND '.join([in_corpus, *ad_conditions])
            rows_where = ' AND '.join(['t.run_id = ?', *ad_conditions])
            with self._connect() as db:
                ads = db.execute(f'SELECT COUNT(*) FROM job_advertisement ja WHERE {count_where}',
                                 [run_id, *ad_arguments]).fetchone()[0]
                rows = db.execute(f'SELECT t.job_advertisement_id, t.rf_sentence_id, t.similarity_score '
                                  f'FROM job_advertisement_rf_similarity_top_1 t '
                                  f'JOIN job_advertisement ja ON ja.id = t.job_advertisement_id '
                                  f'WHERE {rows_where}', [run_id, *ad_arguments]).fetchall()
            return ads, rows
        except Exception as e:
            print(f"Error reading the job advertisement item scores: {str(e)}")
            return None

    def advertisement_description_item_scores(self, run_id: str) -> list[tuple] | None:
        try:
            with self._connect() as db:
                kept = db.execute('SELECT job_advertisement_id, rf_sentence_id, similarity_score '
                                  'FROM job_advertisement_rf_similarity_top_1 '
                                  "WHERE run_id = ? AND part = 'description'", (run_id,)).fetchall()
                replaced = db.execute('''
                    SELECT s.job_advertisement_id, a.rf_sentence_id, MAX(a.similarity_score)
                    FROM job_advertisement_rf_similarity_top_1 t
                        JOIN job_advertisement_sentence s
                            ON s.job_advertisement_id = t.job_advertisement_id AND s.run_id = t.run_id
                               AND s.part = 'description'
                        JOIN job_advertisement_rf_similarity_all a
                            ON a.job_advertisement_sentence_id = s.id AND a.rf_sentence_id = t.rf_sentence_id
                    WHERE t.run_id = ? AND t.part = 'title'
                    GROUP BY s.job_advertisement_id, a.rf_sentence_id
                ''', (run_id,)).fetchall()
            return kept + replaced
        except Exception as e:
            print(f"Error reading the job advertisement description scores: {str(e)}")
            return None

    def curriculum_best_match_sentences(self, run_id: str) -> list[tuple] | None:
        try:
            with self._connect() as db:
                return db.execute('''
                    SELECT t.rf_sentence_id, r.sentence, t.curriculum_sentence_id, c.sentence, t.similarity_score,
                           t.curriculum_key, t.curriculum_syllabus
                    FROM curriculum_rf_similarity_top_1 t
                        JOIN rf_sentence r ON r.id = t.rf_sentence_id
                        JOIN curriculum_sentence c ON c.id = t.curriculum_sentence_id
                    WHERE t.run_id = ? AND t.is_primary = 1
                    ORDER BY t.curriculum_id, t.rf_sentence_id
                ''', (run_id,)).fetchall()
        except Exception as e:
            print(f"Error reading curriculum best matches: {str(e)}")
            return None

    def save_advertisement_similarities(self, rows: list[tuple]) -> int | None:
        try:
            with self._connect() as db:
                db.executemany('INSERT INTO job_advertisement_rf_similarity_all (job_advertisement_sentence_id, '
                               'rf_sentence_id, similarity_score) VALUES (?, ?, ?)', rows)
                db.commit()
            return len(rows)
        except Exception as e:
            print(f"Error saving job_advertisement_rf_similarity_all: {str(e)}")
            return None

    def count_advertisement_similarities(self, run_id: str) -> int | None:
        try:
            with self._connect() as db:
                return db.execute('''
                    SELECT COUNT(*) FROM job_advertisement_rf_similarity_all a
                        JOIN job_advertisement_sentence s ON s.id = a.job_advertisement_sentence_id
                    WHERE s.run_id = ?
                ''', (run_id,)).fetchone()[0]
        except Exception as e:
            print(f"Error counting job_advertisement_rf_similarity_all: {str(e)}")
            return None

    def advertisement_similarity_sample(self, run_id: str, size: int, seed: int) -> list[tuple] | None:
        try:
            with self._connect() as db:
                largest = db.execute('SELECT MAX(id) FROM job_advertisement_rf_similarity_all').fetchone()[0]
                if not largest:
                    return []
                ids = sorted(set(np.random.default_rng(seed).integers(1, largest + 1, size).tolist()))
                rows = db.execute('''
                    SELECT a.similarity_score, r.sentence_embedding, r.embedding_dtype,
                           s.sentence_embedding, s.embedding_dtype
                    FROM job_advertisement_rf_similarity_all a
                        JOIN rf_sentence r ON r.id = a.rf_sentence_id
                        JOIN job_advertisement_sentence s ON s.id = a.job_advertisement_sentence_id
                    WHERE a.id IN (SELECT value FROM json_each(?)) AND s.run_id = ?
                ''', (json.dumps(ids), run_id)).fetchall()
            return [(score, np.frombuffer(rf_blob, dtype=np.dtype(rf_dtype)),
                     np.frombuffer(sentence_blob, dtype=np.dtype(sentence_dtype)))
                    for score, rf_blob, rf_dtype, sentence_blob, sentence_dtype in rows]
        except Exception as e:
            print(f"Error sampling job_advertisement_rf_similarity_all: {str(e)}")
            return None

    def refresh_advertisement_best_matches(self, run_id: str, ads_per_step: int = 500) -> int | None:
        try:
            with self._connect() as db:
                ad_ids = [row[0] for row in db.execute(
                    'SELECT DISTINCT job_advertisement_id FROM job_advertisement_sentence WHERE run_id = ? '
                    'ORDER BY job_advertisement_id', (run_id,))]
                db.execute('DELETE FROM job_advertisement_rf_similarity_top_1 WHERE run_id = ?', (run_id,))
                for start in range(0, len(ad_ids), ads_per_step):
                    step = ad_ids[start:start + ads_per_step]
                    db.execute('''
                        INSERT INTO job_advertisement_rf_similarity_top_1 (run_id, rf_sentence_id,
                            job_advertisement_sentence_id, similarity_score, job_advertisement_id, job_key,
                            country_id, part)
                        SELECT ?, r.rf_sentence_id, r.job_advertisement_sentence_id, r.similarity_score,
                               r.job_advertisement_id, ja.job_key, ja.country_id, r.part
                        FROM (
                            SELECT a.rf_sentence_id, a.job_advertisement_sentence_id, a.similarity_score,
                                   s.job_advertisement_id, s.part,
                                   ROW_NUMBER() OVER (PARTITION BY s.job_advertisement_id, a.rf_sentence_id
                                                      ORDER BY a.similarity_score DESC,
                                                               a.job_advertisement_sentence_id) AS rank
                            FROM job_advertisement_sentence s
                                JOIN job_advertisement_rf_similarity_all a ON a.job_advertisement_sentence_id = s.id
                            WHERE s.run_id = ? AND s.job_advertisement_id BETWEEN ? AND ?
                        ) r
                            JOIN job_advertisement ja ON ja.id = r.job_advertisement_id
                        WHERE r.rank = 1
                    ''', (run_id, run_id, step[0], step[-1]))
                db.commit()
                return db.execute('SELECT COUNT(*) FROM job_advertisement_rf_similarity_top_1 WHERE run_id = ?',
                                  (run_id,)).fetchone()[0]
        except Exception as e:
            print(f"Error refreshing job_advertisement_rf_similarity_top_1: {str(e)}")
            return None

    def check_advertisement_best_matches(self, run_id: str) -> dict | None:
        try:
            with self._connect() as db:
                one = lambda query, *args: db.execute(query, args).fetchone()[0]
                result = {
                    "statements": one('SELECT COUNT(*) FROM rf_sentence WHERE run_id = ?', run_id),
                    "ads": one('SELECT COUNT(DISTINCT job_advertisement_id) FROM job_advertisement_sentence '
                               'WHERE run_id = ?', run_id),
                    "sentences": one('SELECT COUNT(*) FROM job_advertisement_sentence WHERE run_id = ?', run_id),
                    "all_rows": one('SELECT COUNT(*) FROM job_advertisement_rf_similarity_all a '
                                    'JOIN job_advertisement_sentence s ON s.id = a.job_advertisement_sentence_id '
                                    'WHERE s.run_id = ?', run_id),
                    "top_1_rows": one('SELECT COUNT(*) FROM job_advertisement_rf_similarity_top_1 WHERE run_id = ?',
                                      run_id),
                    "not_max": one('''
                        SELECT COUNT(*) FROM job_advertisement_rf_similarity_top_1 t
                            JOIN (SELECT s.job_advertisement_id, a.rf_sentence_id, MAX(a.similarity_score) AS best
                                  FROM job_advertisement_sentence s
                                      JOIN job_advertisement_rf_similarity_all a
                                        ON a.job_advertisement_sentence_id = s.id
                                  WHERE s.run_id = ?
                                  GROUP BY s.job_advertisement_id, a.rf_sentence_id) m
                              ON m.job_advertisement_id = t.job_advertisement_id AND m.rf_sentence_id = t.rf_sentence_id
                        WHERE t.run_id = ? AND t.similarity_score <> m.best
                    ''', run_id, run_id),
                    "wrong_sentence": one('''
                        SELECT COUNT(*) FROM job_advertisement_rf_similarity_top_1 t
                            JOIN job_advertisement_sentence s ON s.id = t.job_advertisement_sentence_id
                        WHERE t.run_id = ? AND (s.job_advertisement_id <> t.job_advertisement_id OR s.run_id <> t.run_id)
                    ''', run_id),
                }
                return result
        except Exception as e:
            print(f"Error checking job_advertisement_rf_similarity_top_1: {str(e)}")
            return None

    def save_training_similarities(self, rows: list[tuple]) -> int | None:
        try:
            with self._connect() as db:
                db.executemany(
                    'INSERT INTO industry_training_rf_similarity_all (run_id, rf_sentence_id, '
                    'industry_training_sentence_id, similarity_score, industry_training_id, '
                    'industry_training_code) VALUES (?, ?, ?, ?, ?, ?)', rows)
                db.commit()
            return len(rows)
        except Exception as e:
            print(f"Error saving industry training similarities: {str(e)}")
            return None

    def refresh_training_best_matches(self, run_id: str) -> int | None:
        try:
            with self._connect() as db:
                db.execute('DELETE FROM industry_training_rf_similarity_top_1 WHERE run_id = ?', (run_id,))
                db.execute("""
                    WITH ranked AS (
                        SELECT a.*, s.sentence AS sentence_text,
                               ROW_NUMBER() OVER (PARTITION BY a.industry_training_id, a.rf_sentence_id
                                                  ORDER BY a.similarity_score DESC,
                                                           a.industry_training_sentence_id) AS rank
                        FROM industry_training_rf_similarity_all a
                            JOIN industry_training_sentence s
                              ON s.id = a.industry_training_sentence_id
                        WHERE a.run_id = ?
                    ),
                    best AS (
                        SELECT industry_training_id, rf_sentence_id, sentence_text
                        FROM ranked WHERE rank = 1
                    )
                    INSERT INTO industry_training_rf_similarity_top_1
                        (run_id, rf_sentence_id, industry_training_sentence_id, similarity_score,
                         industry_training_id, industry_training_code, is_primary)
                    SELECT r.run_id, r.rf_sentence_id, r.industry_training_sentence_id, r.similarity_score,
                           r.industry_training_id, r.industry_training_code,
                           CASE WHEN r.rank = 1 THEN 1 ELSE 0 END
                    FROM ranked r
                        JOIN best b ON b.industry_training_id = r.industry_training_id
                                   AND b.rf_sentence_id = r.rf_sentence_id
                                   AND b.sentence_text = r.sentence_text
                    ORDER BY r.industry_training_id, r.rf_sentence_id, r.rank
                """, (run_id,))
                db.commit()
                return db.execute('SELECT COUNT(*) FROM industry_training_rf_similarity_top_1 '
                                  'WHERE run_id = ?', (run_id,)).fetchone()[0]
        except Exception as e:
            print(f"Error refreshing industry_training_rf_similarity_top_1: {str(e)}")
            return None

    def training_item_scores(self, run_id: str, codes: list[str] | None = None) \
            -> list[tuple] | None:
        try:
            query = ('SELECT t.code, t.variant, p.rf_sentence_id, p.similarity_score, s.sentence '
                     'FROM industry_training_rf_similarity_top_1 p '
                     '    JOIN industry_training t ON t.id = p.industry_training_id '
                     '    JOIN industry_training_sentence s ON s.id = p.industry_training_sentence_id '
                     'WHERE p.run_id = ? AND p.is_primary = 1')
            parameters: list = [run_id]
            if codes:
                query += f" AND t.code IN ({','.join('?' * len(codes))})"
                parameters += list(codes)
            query += ' ORDER BY t.code, t.variant, p.rf_sentence_id'
            with self._connect() as db:
                return db.execute(query, parameters).fetchall()
        except Exception as e:
            print(f"Error reading industry training item scores: {str(e)}")
            return None

    def count_curriculum_best_matches(self, run_id: str) -> int:
        return self._one("SELECT COUNT(*) FROM curriculum_rf_similarity_top_1 WHERE run_id = ? AND is_primary = 1",
                         [run_id])[0]

    def count_advertisement_best_matches(self, run_id: str) -> int:
        return self._one("SELECT COUNT(*) FROM job_advertisement_rf_similarity_top_1 WHERE run_id = ?", [run_id])[0]

    def statements_covered_per_curriculum(self, run_id: str, threshold: float) -> dict:
        return dict(self._all(
            "SELECT curriculum_key, COUNT(DISTINCT rf_sentence_id) FROM curriculum_rf_similarity_top_1 "
            "WHERE run_id = ? AND is_primary = 1 AND similarity_score >= ? GROUP BY curriculum_key", [run_id, threshold]))

    def advertisements_with_statement(self, run_id: str, threshold: float) -> int:
        return self._one(
            "SELECT COUNT(DISTINCT job_advertisement_id) FROM job_advertisement_rf_similarity_top_1 "
            "WHERE run_id = ? AND similarity_score >= ?", [run_id, threshold])[0]

    def curriculum_best_match_rows(self, run_id: str) -> list[tuple]:
        return self._all("SELECT curriculum_key, rf_sentence_id, curriculum_sentence_id, similarity_score "
                         "FROM curriculum_rf_similarity_top_1 WHERE run_id = ? AND is_primary = 1", [run_id])

    def curriculum_matches_above(self, run_id: str, threshold: float) -> list[tuple]:
        return self._all("SELECT curriculum_key, rf_sentence_id, curriculum_sentence_id FROM curriculum_rf_similarity_all "
                         "WHERE run_id = ? AND similarity_score >= ?", [run_id, threshold])

    def advertisement_sentences_for_statement(self, statement: str, threshold: float) -> list[tuple]:
        return self._all("SELECT s.sentence FROM job_advertisement_rf_similarity_top_1 t "
                         "JOIN rf_sentence r ON r.id = t.rf_sentence_id "
                         "JOIN job_advertisement_sentence s ON s.id = t.job_advertisement_sentence_id "
                         "WHERE r.sentence = ? AND t.similarity_score >= ?", (statement, threshold))

    def training_statements_above(self, training_id: int, threshold: float) -> set[int]:
        return {s for (s,) in self._all("SELECT DISTINCT rf_sentence_id FROM industry_training_rf_similarity_top_1 "
                                        "WHERE industry_training_id = ? AND is_primary = 1 AND similarity_score >= ?",
                                        [training_id, threshold])}

    def advertisement_best_match_rows(self, run_id: str) -> list[tuple]:
        return self._all("SELECT job_advertisement_id, rf_sentence_id, similarity_score, job_advertisement_sentence_id "
                         "FROM job_advertisement_rf_similarity_top_1 WHERE run_id = ?", [run_id])

    def count_training_similarities(self, run_id: str, training_id: int) -> int:
        return self._one("SELECT COUNT(*) FROM industry_training_rf_similarity_all "
                         "WHERE run_id = ? AND industry_training_id = ?", [run_id, int(training_id)])[0]

    def count_training_best_matches(self, run_id: str) -> int:
        return self._one("SELECT COUNT(*) FROM industry_training_rf_similarity_top_1 "
                         "WHERE run_id = ? AND is_primary = 1", [run_id])[0]
