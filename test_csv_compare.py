import unittest

from csv_compare import compare_records, index_records
from csv_reduce import ReductionInterrupted, reduce_csv, split_records


class ComparisonTests(unittest.TestCase):
    def test_reports_changes_by_id_instead_of_position(self):
        base = index_records({"registros": [
            {"id": "A", "codigo": "00123", "valor": None},
            {"id": "B", "codigo": "ABC"},
            {"id": "C", "codigo": "XYZ"},
        ]}, "id")
        candidate = index_records({"registros": [
            {"id": "C", "codigo": "XYZ"},
            {"id": "D", "codigo": "DEF"},
            {"id": "A", "codigo": 123},
        ]}, "id")
        changes = compare_records(base, candidate)
        self.assertEqual([entry["id"] for entry in changes["agregados"]], ["D"])
        self.assertEqual([entry["id"] for entry in changes["eliminados"]], ["B"])
        self.assertEqual(changes["modificados"], [{"id": "A", "campos": [
            {"campo": "codigo", "base": {"valor": "00123"}, "candidata": {"valor": 123}},
            {"campo": "valor", "base": {"valor": None}, "candidata": {}},
        ]}])

    def test_rejects_duplicate_record_ids(self):
        with self.assertRaisesRegex(ValueError, "Clave duplicada"):
            index_records({"registros": [{"id": "A"}, {"id": "A"}]}, "id")

    def test_compares_rejections_separately_from_records(self):
        self.assertFalse(any(compare_records("csv_invalido", "csv_invalido").values()))
        changes = compare_records("csv_invalido", {})
        self.assertEqual(changes["rechazo"], {"base": "csv_invalido", "candidata": None})
        self.assertEqual(changes["agregados"], [])


class ReductionTests(unittest.TestCase):
    def test_preserves_bom_line_endings_and_quoted_multiline_fields(self):
        content = b'\xef\xbb\xbf"id",valor\r\na,"con\r\nsalto"\r\nb,normal\r\nc,final'
        header, records = split_records(content)
        self.assertEqual(header, b'\xef\xbb\xbf"id",valor\r\n')
        self.assertEqual(records, [b'a,"con\r\nsalto"\r\n', b"b,normal\r\n", b"c,final"])

        def reproduces(sample):
            return records[0] in sample and records[2] in sample

        result = reduce_csv(content, reproduces, 30)
        self.assertEqual(result.content, header + records[0] + records[2])
        self.assertTrue(result.verified)

    def test_reports_incomplete_reduction_at_the_trial_limit(self):
        content = b"id\na\nb\nc\n"

        def reproduces(sample):
            return b"a\n" in sample

        result = reduce_csv(content, reproduces, 2)
        self.assertEqual(result.trials, 2)
        self.assertFalse(result.verified)
        self.assertTrue(reproduces(result.content))

    def test_does_not_certify_a_trial_that_could_not_run(self):
        content = b"id\na\nb\n"

        def interrupted(_):
            raise ReductionInterrupted("No se pudo ejecutar el importador.")

        result = reduce_csv(content, interrupted, 4)
        self.assertEqual(result.content, content)
        self.assertFalse(result.verified)
        self.assertIn("No se pudo ejecutar", result.detail)

    def test_reports_malformed_csv_as_unreducible(self):
        result = reduce_csv(b'id\na,"abierta\n', lambda _: False, 30)
        self.assertIsNone(result.content)
        self.assertFalse(result.verified)


if __name__ == "__main__":
    unittest.main()
