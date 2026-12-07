"""Regression for the tenth review round: handover data is kept per deployment."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

import handover
from state import StateError, Store

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures" / "producer-manifest.json"
ACCOUNT = {"username": "bot-user", "userId": 4242}
BOUNDARY = handover.parse_ts("2030-01-02T03:04:05.000001+00:00")


def manifest_a() -> dict:
    return json.loads(FIXTURE.read_bytes())


def manifest_b() -> dict:
    """Deployment B: the same account and boundary, other projects."""
    doc = manifest_a()
    old_dep = doc["source"]["deploymentId"]

    def job(j: str | None) -> str | None:
        if j is None:
            return None
        dep, proj, rest = j.split(":", 2)
        assert dep == old_dep
        return f"dep-b:p{int(proj[1:]) + 1000}:{rest}"

    doc["source"]["deploymentId"] = "dep-b"
    doc["source"]["stateSha256"] = "e" * 64
    for item in doc["requests"] + doc["pendingReplies"] + doc["publications"]:
        item["projectId"] += 1000
        item["jobId"] = job(item["jobId"])
    for rep in doc["pendingReplies"]:
        kind = rep["marker"].split(":")[1]
        rep["marker"] = f"<!-- khrbot:{kind}:{rep['jobId']} -->"
    return doc


def raw(doc: dict) -> bytes:
    return json.dumps(doc).encode()


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.state = Path(self._tmp.name) / "state"
        self.store = Store(self.state)

    def tearDown(self) -> None:
        self.store.close()
        self._tmp.cleanup()

    def load(self, doc: dict) -> dict[str, int]:
        return handover.apply(
            self.store, handover.validate(raw(doc), ACCOUNT, BOUNDARY)
        )

    def replies(self) -> dict[str, int]:
        """Stored pending replies per deployment, read from each job id."""
        out: dict[str, int] = {}
        for (job,) in self.store.db.execute("SELECT job_id FROM pending_replies"):
            dep = job.split(":")[0]
            out[dep] = out.get(dep, 0) + 1
        return out

    def stored_deployments(self) -> dict[str, str]:
        return {
            r[0]: r[1]
            for r in self.store.db.execute(
                "SELECT job_id || ':' || kind, deployment_id FROM pending_replies"
            )
        }

    def reopen(self) -> None:
        self.store.close()
        self.store = Store(self.state)


class TwoDeploymentTests(Base):
    def test_second_deployment_keeps_the_first_ones_replies(self) -> None:
        a, b = manifest_a(), manifest_b()
        self.load(a)
        self.assertEqual(self.replies(), {"demo-dep": 3})
        self.load(b)
        self.assertEqual(self.replies(), {"demo-dep": 3, "dep-b": 3})
        counts = self.load(a)  # the same A again: nothing to restore
        self.assertEqual(counts["unchanged"], len(a["requests"]))
        self.assertEqual(self.replies(), {"demo-dep": 3, "dep-b": 3})

    def test_newer_manifest_replaces_only_its_own_replies(self) -> None:
        self.load(manifest_a())
        self.load(manifest_b())
        newer = manifest_a()
        newer["source"]["exportedAt"] = "2030-03-01T00:00:00Z"
        newer["source"]["stateSha256"] = "f" * 64
        newer["pendingReplies"] = [
            r for r in newer["pendingReplies"] if ":failed:" not in r["marker"]
        ]
        self.load(newer)
        self.assertEqual(self.replies(), {"demo-dep": 2, "dep-b": 3})

    def test_every_handover_row_records_its_deployment(self) -> None:
        self.load(manifest_a())
        self.load(manifest_b())
        for table, column, where in (
            ("pending_replies", "deployment_id", "1"),
            ("source_publications", "deployment_id", "1"),
            ("requests", "handover_deployment", "handover_json IS NOT NULL"),
        ):
            deps = {
                r[0]
                for r in self.store.db.execute(
                    f"SELECT {column} FROM {table} WHERE {where}"
                )
            }
            self.assertEqual(deps, {"demo-dep", "dep-b"}, table)

    def test_stale_check_stays_per_deployment(self) -> None:
        self.load(manifest_a())
        newer_b = manifest_b()
        newer_b["source"]["exportedAt"] = "2030-04-01T00:00:00Z"
        self.load(newer_b)
        # An A manifest older than B's export is still A's newest: accepted.
        older_than_b = manifest_a()
        older_than_b["source"]["exportedAt"] = "2030-03-01T00:00:00Z"
        older_than_b["source"]["stateSha256"] = "d" * 64
        self.load(older_than_b)
        older_b = manifest_b()
        older_b["source"]["exportedAt"] = "2030-03-15T00:00:00Z"
        older_b["source"]["stateSha256"] = "9" * 64
        with self.assertRaises(StateError):
            self.load(older_b)


class BackfillTests(Base):
    """A state file from before the deployment columns gets them on open."""

    def blank(self, table: str, column: str) -> None:
        self.store.db.execute(f"UPDATE {table} SET {column} = NULL")

    def blank_all(self) -> None:
        self.blank("pending_replies", "deployment_id")
        self.blank("source_publications", "deployment_id")
        self.blank("requests", "handover_deployment")

    def test_rows_get_the_deployment_named_in_their_job_id(self) -> None:
        self.load(manifest_a())
        self.load(manifest_b())
        self.blank("pending_replies", "deployment_id")
        self.blank("source_publications", "deployment_id")
        # Superseded requests have no job id; with two deployments they could
        # not be placed (see the refusal test), so only the others are blank.
        self.store.db.execute(
            "UPDATE requests SET handover_deployment = NULL WHERE job_id IS NOT NULL"
        )
        self.reopen()
        self.assertEqual(self.replies(), {"demo-dep": 3, "dep-b": 3})
        for key, dep in self.stored_deployments().items():
            self.assertEqual(dep, key.split(":")[0])
        deps = {
            (r[0].split(":")[0], r[1])
            for r in self.store.db.execute(
                "SELECT job_id, handover_deployment FROM requests "
                "WHERE job_id IS NOT NULL"
            )
        }
        self.assertTrue(all(a == b for a, b in deps), deps)
        # And a newer A still touches only A.
        newer = manifest_a()
        newer["source"]["exportedAt"] = "2030-03-01T00:00:00Z"
        newer["source"]["stateSha256"] = "f" * 64
        newer["pendingReplies"] = []
        self.load(newer)
        self.assertEqual(self.replies(), {"dep-b": 3})

    def test_request_without_a_job_id_and_one_deployment(self) -> None:
        doc = manifest_a()
        superseded = copy.deepcopy(doc["requests"][0])
        superseded.update(noteId=9001, jobId=None, state="superseded", replyNoteId=None)
        doc["requests"].append(superseded)
        doc["requests"].sort(key=lambda r: (r["projectId"], r["noteId"]))
        self.load(doc)
        self.blank_all()
        self.reopen()
        row = self.store.get(superseded["projectId"], 9001)
        self.assertEqual(row["handover_deployment"], "demo-dep")

    def test_request_without_a_job_id_and_two_deployments_is_refused(self) -> None:
        doc = manifest_a()
        superseded = copy.deepcopy(doc["requests"][0])
        superseded.update(noteId=9001, jobId=None, state="superseded", replyNoteId=None)
        doc["requests"].append(superseded)
        doc["requests"].sort(key=lambda r: (r["projectId"], r["noteId"]))
        self.load(doc)
        self.load(manifest_b())
        self.blank_all()
        self.store.close()
        with self.assertRaises(StateError) as cm:
            Store(self.state)
        self.assertIn("cannot tell which handover deployment", str(cm.exception))
        self.store = Store(self.state, readonly=True)  # for tearDown

    def test_job_id_of_a_deployment_never_imported_is_refused(self) -> None:
        self.load(manifest_a())
        self.store.db.execute(
            "UPDATE pending_replies SET deployment_id = NULL, "
            "job_id = replace(job_id, 'demo-dep', 'ghost')"
        )
        self.store.close()
        with self.assertRaises(StateError):
            Store(self.state)
        self.store = Store(self.state, readonly=True)
