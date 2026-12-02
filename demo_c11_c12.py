"""C11/C12 demo: named savepoint, audit, SAVE POINT text, conformance."""

import os
import tempfile

from rhi_mynd.conformance import run_conformance
from rhi_mynd.savepoints import SavepointStore, render_save_point_text
from rhi_mynd.store import Store


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        store = Store(home)
        mind = store.open()
        mind.ingest("the ledger remembers what the instance forgets")
        mind.ingest("patterns repeat patterns repeat")

        sps = SavepointStore(home)
        record = sps.save_named(mind, "demo checkpoint", reason="C11 demo")
        print(f"Named savepoint: {record['slug']} "
              f"(checksum {record['checksum'][:16]}...)")

        print()
        print(render_save_point_text(mind, home))

        audit = sps.audit()
        print(f"Audit ok: {audit['ok']} ({len(audit['savepoints'])} savepoints, "
              f"{audit['corrupt_count']} corrupt)")
        store.release_lock()

    report = run_conformance()
    print(f"Conformance: {report['passed']} passed, {report['failed']} failed")
    for check in report["checks"]:
        print(f"  {'PASS' if check['ok'] else 'FAIL'}  {check['name']}")


if __name__ == "__main__":
    main()
