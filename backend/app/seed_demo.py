"""Demo data for the pilot UI.

WARNING: this script deletes existing transactions, physical counts and
Knowledge Base content, then creates a realistic demo set through the normal
service layer (so all approval and stock rules are enforced).

Run from the backend/ folder:
    .venv\\Scripts\\python.exe -m app.seed_demo

Users and items come from app.seed. Run app.seed first if the database is empty.
"""

import psycopg

from app.core.config import settings
from app.database.connection import conninfo
from app.schemas.knowledge import (
    AnswerCreate,
    ChunkCreate,
    MappingCreate,
    QuestionCreate,
    SourceCreate,
)
from app.schemas.transactions import (
    ApprovalDecisionIn,
    CountCreate,
    CountReviewIn,
    TransactionCreate,
)
from app.services import approval_service, knowledge_service, stock_service, transaction_service

TYPE_PREFIX = {
    "OPENING": "OPN",
    "RECEIPT": "GRN",
    "ISSUE": "ISS",
    "RETURN": "RET",
    "ADJUSTMENT_IN": "COR",
    "ADJUSTMENT_OUT": "COR",
}

_counters: dict[str, int] = {}


def next_ref(prefix: str) -> str:
    _counters[prefix] = _counters.get(prefix, 0) + 1
    return f"{prefix}-{_counters[prefix]:04d}"


def load_user(db: psycopg.Connection, username: str, role: str) -> dict:
    row = db.execute(
        "SELECT user_id, full_name, username, role, is_active FROM app_users WHERE username = %s",
        (username,),
    ).fetchone()
    if not row or row["role"] != role:
        raise SystemExit(
            f"User '{username}' with role {role} is missing. Run: .venv\\Scripts\\python.exe -m app.seed"
        )
    return row


def load_items(db: psycopg.Connection) -> dict[str, int]:
    rows = db.execute("SELECT item_id, item_code FROM inventory_items").fetchall()
    mapping = {r["item_code"]: r["item_id"] for r in rows}
    for code in ("FAB-001", "THR-001", "BTN-001", "ZIP-001"):
        if code not in mapping:
            raise SystemExit(
                f"Item {code} is missing. Run: .venv\\Scripts\\python.exe -m app.seed"
            )
    return mapping


class Ledger:
    """Small helper that submits transactions through the real service layer."""

    def __init__(self, db: psycopg.Connection, officer: dict, manager: dict):
        self.db = db
        self.officer = officer
        self.manager = manager
        self.submitted = 0
        self.approved = 0
        self.rejected = 0
        self.pending = 0

    def submit(self, item_id, tx_type, quantity, *, by=None, note=None, lot=None,
               condition="USABLE", ref=None):
        payload = TransactionCreate(
            item_id=item_id,
            transaction_type=tx_type,
            stock_condition=condition,
            quantity=quantity,
            lot_number=lot,
            reference_note=note,
            transaction_ref=ref or next_ref(TYPE_PREFIX[tx_type]),
        )
        tx = transaction_service.create_transaction(self.db, payload, by or self.officer)
        self.submitted += 1
        self.pending += 1
        return tx

    def approve(self, tx, note=None):
        result = approval_service.decide_transaction(
            self.db,
            tx["transaction_id"],
            ApprovalDecisionIn(decision="APPROVED", decision_note=note),
            self.manager,
        )
        self.approved += 1
        self.pending -= 1
        return result

    def reject(self, tx, note=None):
        result = approval_service.decide_transaction(
            self.db,
            tx["transaction_id"],
            ApprovalDecisionIn(decision="REJECTED", decision_note=note),
            self.manager,
        )
        self.rejected += 1
        self.pending -= 1
        return result

    def do(self, item_id, tx_type, quantity, *, by=None, note=None, lot=None,
           condition="USABLE", decision_note=None):
        tx = self.submit(item_id, tx_type, quantity, by=by, note=note, lot=lot, condition=condition)
        return self.approve(tx, decision_note)


def reset_transactional_data(db: psycopg.Connection) -> None:
    db.execute(
        """
        TRUNCATE TABLE
            transaction_approvals,
            physical_stock_counts,
            stock_transactions,
            knowledge_chunks,
            question_answer_mapping,
            knowledge_answers,
            knowledge_questions,
            knowledge_sources
        RESTART IDENTITY CASCADE
        """
    )


def seed_stock(db: psycopg.Connection, officer: dict, manager: dict, items: dict[str, int]) -> None:
    book = Ledger(db, officer, manager)
    fab, thr, btn, zip_ = items["FAB-001"], items["THR-001"], items["BTN-001"], items["ZIP-001"]

    # ---------- Woven Fabric (Meter, minimum 100) ----------
    book.do(fab, "OPENING", 600, by=manager, note="Opening balance from stock take",
            decision_note="Opening stock confirmed.")
    book.do(fab, "RECEIPT", 150, lot="LOT-2601-01", note="Supplier: Indus Textiles · Challan 4471",
            decision_note="Delivery checked against challan.")
    book.do(fab, "RECEIPT", 200, lot="LOT-2601-02", note="Supplier: Indus Textiles · Challan 4520",
            decision_note="Quantity and shade match the order.")
    book.do(fab, "RECEIPT", 100, lot="LOT-2601-03", note="Supplier: Crescent Weaving · Challan 8812",
            decision_note="Approved for production use.")
    for qty, batch in [(60, "WP-104"), (80, "WP-105"), (75, "WP-106"), (90, "WP-107"),
                       (60, "WP-108"), (85, "WP-109"), (70, "WP-110"), (65, "WP-111"),
                       (75, "WP-112")]:
        book.do(fab, "ISSUE", qty, note=f"Batch {batch} · Cut room",
                decision_note="Production request checked.")
    book.do(fab, "RETURN", 10, lot="LOT-2601-02", note="Returned cut pieces from WP-110",
            decision_note="Fabric is usable, back to stock.")

    fabric_count = transaction_service.create_count(
        db,
        CountCreate(
            item_id=fab,
            counted_quantity=395,
            counted_condition="USABLE",
            notes="Month-end floor count, cut room and fabric racks",
        ),
        officer,
    )
    reviewed = approval_service.review_count(
        db,
        fabric_count["count_id"],
        CountReviewIn(
            review_status="REVIEWED",
            notes="Count verified with the floor supervisor.",
            create_adjustment=True,
        ),
        manager,
    )
    if reviewed["adjustment_transaction_id"]:
        adjustment = transaction_service.fetch_transaction(db, reviewed["adjustment_transaction_id"])
        book.pending += 1
        book.submitted += 1
        book.approve(adjustment, "Correction approved from the physical count.")

    # ---------- Sewing Thread (Cone, minimum 5) ----------
    book.do(thr, "OPENING", 30, by=manager, note="Opening balance from stock take",
            decision_note="Opening stock confirmed.")
    book.do(thr, "RECEIPT", 10, lot="THR-LOT-14", note="Supplier: Apex Threads · Challan 2201",
            decision_note="Cone count verified.")
    book.do(thr, "RECEIPT", 12, lot="THR-LOT-15", note="Supplier: Apex Threads · Challan 2218",
            decision_note="Shade matches approved sample.")
    book.do(thr, "RECEIPT", 10, lot="THR-LOT-16", note="Supplier: Apex Threads · Challan 2230",
            decision_note="Approved.")
    for qty, batch in [(6, "WP-104"), (7, "WP-105"), (6, "WP-106"), (7, "WP-107"),
                       (6, "WP-108"), (7, "WP-109"), (6, "WP-110"), (7, "WP-111"),
                       (4, "WP-112"), (3, "WP-113")]:
        book.do(thr, "ISSUE", qty, note=f"Line 2 · Batch {batch}", decision_note="Issued to sewing line.")
    book.do(thr, "RETURN", 3, lot="THR-LOT-14", note="Unused cones returned from Line 2",
            decision_note="Cones are usable.")
    book.do(thr, "ADJUSTMENT_OUT", 2, note="Two cones damaged while shifting to shelf B",
            decision_note="Damaged cones written off.")

    # Pending receipt: thread restock waiting for the manager.
    book.submit(thr, "RECEIPT", 10, lot="THR-LOT-17", note="Supplier: Apex Threads · Challan 2255")

    # ---------- Button (Piece, minimum 200) ----------
    book.do(btn, "OPENING", 1000, by=manager, note="Opening balance from stock take",
            decision_note="Opening stock confirmed.")
    book.do(btn, "RECEIPT", 250, lot="BTN-LOT-08", note="Supplier: Unity Trims · Challan 5102",
            decision_note="Counted in sealed packs.")
    book.do(btn, "RECEIPT", 300, lot="BTN-LOT-09", note="Supplier: Unity Trims · Challan 5147",
            decision_note="Approved.")
    book.do(btn, "RECEIPT", 200, lot="BTN-LOT-10", note="Supplier: Unity Trims · Challan 5190",
            decision_note="Approved.")
    for qty, batch in [(80, "WP-104"), (90, "WP-105"), (70, "WP-106"), (85, "WP-107"),
                       (60, "WP-108"), (75, "WP-109"), (95, "WP-110"), (70, "WP-111")]:
        book.do(btn, "ISSUE", qty, note=f"Batch {batch} · Button attach", decision_note="Issued to line.")
    button_count = transaction_service.create_count(
        db,
        CountCreate(
            item_id=btn,
            counted_quantity=1125,
            counted_condition="USABLE",
            notes="Button bin count, no difference",
        ),
        officer,
    )
    approval_service.review_count(
        db,
        button_count["count_id"],
        CountReviewIn(review_status="REVIEWED", notes="Matches the system record.", create_adjustment=False),
        manager,
    )
    book.do(btn, "ADJUSTMENT_OUT", 15, note="Loose and dented buttons rejected at inspection",
            decision_note="Rejected buttons removed from usable stock.")

    # ---------- Zipper (Piece, minimum 100) ----------
    book.do(zip_, "OPENING", 600, by=manager, note="Opening balance from stock take",
            decision_note="Opening stock confirmed.")
    book.do(zip_, "RECEIPT", 120, lot="ZIP-LOT-21", note="Supplier: Unity Trims · Challan 6103",
            decision_note="Seals intact, approved.")
    book.do(zip_, "RECEIPT", 150, lot="ZIP-LOT-22", note="Supplier: Unity Trims · Challan 6148",
            decision_note="Approved.")
    book.do(zip_, "RECEIPT", 100, lot="ZIP-LOT-23", note="Supplier: Unity Trims · Challan 6192",
            decision_note="Approved.")
    for qty, batch in [(45, "WP-104"), (50, "WP-105"), (40, "WP-106"), (55, "WP-107"),
                       (35, "WP-108"), (60, "WP-109"), (40, "WP-110"), (45, "WP-111")]:
        book.do(zip_, "ISSUE", qty, note=f"Batch {batch} · Fly zipper", decision_note="Issued to line.")

    # Rejected correction, pending correction and a cancelled duplicate receipt.
    rejected = book.submit(zip_, "ADJUSTMENT_OUT", 10, note="Zippers missing from bin C")
    book.reject(rejected, "No evidence found. Recount the bin before a correction.")
    book.submit(zip_, "ADJUSTMENT_IN", 2, note="Two zippers found in packing area")

    duplicate = book.submit(btn, "RECEIPT", 25, lot="BTN-LOT-11", note="Duplicate delivery note")
    transaction_service.cancel_transaction(db, duplicate["transaction_id"], officer)
    book.pending -= 1

    # Pending physical count for the manager to review (zipper counted 2 above system).
    transaction_service.create_count(
        db,
        CountCreate(
            item_id=zip_,
            counted_quantity=602,
            counted_condition="USABLE",
            notes="Two zippers found in the packing area during the count",
        ),
        officer,
    )

    print(f"Transactions: {book.submitted} submitted, {book.approved} approved, "
          f"{book.rejected} rejected, {book.pending} pending, 1 cancelled")


def seed_knowledge(db: psycopg.Connection, manager: dict) -> None:
    def source(title, source_type, ref, chunks, approve=True):
        created = knowledge_service.create_source(
            db,
            SourceCreate(source_title=title, source_type=source_type, file_name=f"{ref}.pdf",
                         source_reference=ref),
            manager,
        )
        for index, text in enumerate(chunks, start=1):
            knowledge_service.create_chunk(
                db,
                created["source_id"],
                ChunkCreate(chunk_text=text, chunk_number=index, page_number=index),
            )
        if approve:
            created = knowledge_service.set_source_status(db, created["source_id"], "APPROVED", manager)
        return created

    receipt_sop = source(
        "Goods Receipt SOP", "SOP", "SOP-INV-001",
        [
            "Match the delivered quantity with the supplier challan before unloading. "
            "Record the lot number and colour for fabric.",
            "Submit a goods receipt in Store Transactions. Usable stock changes only after "
            "the Inventory Manager approves the receipt.",
        ],
    )
    issue_sop = source(
        "Stock Issue and Return SOP", "SOP", "SOP-INV-002",
        [
            "Check the production batch requirement and confirm usable stock before submitting "
            "an issue request. Pending issues reduce available stock.",
            "Returned material goes back to usable stock only after the Inventory Manager "
            "approves the return. Use Damaged if it cannot return to production.",
        ],
    )
    correction_sop = source(
        "Stock Correction SOP", "SOP", "SOP-INV-003",
        [
            "A stock correction fixes a difference between physical stock and the system record. "
            "Choose increase or decrease and write the reason.",
            "The Inventory Manager must approve the correction before stock changes. Approved "
            "corrections appear in transaction history.",
        ],
    )
    count_policy = source(
        "Physical Stock Count Policy", "POLICY", "POL-INV-004",
        [
            "Physical counts are recorded by the Inventory Officer. The system quantity is saved "
            "with the count. The Inventory Manager reviews the count and may create a stock "
            "correction for the difference.",
        ],
    )
    draft_manual = source(
        "Sewing Thread Storage Guidelines", "MANUAL", "MAN-INV-005",
        ["Sewing thread cones should be stored away from direct sunlight and humid areas."],
        approve=False,
    )
    approval_policy = source(
        "Stock Approval Policy", "POLICY", "POL-INV-006",
        [
            "Only the Inventory Manager can approve or reject stock transactions and review "
            "physical counts. AI agents give advice only and cannot approve or change stock.",
        ],
    )

    def question(text):
        return knowledge_service.create_question(
            db, QuestionCreate(question_text=text, language_code="en"), manager
        )

    def answer(text, answer_type, src, approve=True):
        created = knowledge_service.create_answer(
            db,
            AnswerCreate(answer_text=text, answer_type=answer_type, source_id=src["source_id"]),
            manager,
        )
        if approve:
            created = knowledge_service.approve_answer(db, created["answer_id"], manager)
        return created

    def link(q, a, note, priority):
        knowledge_service.create_mapping(
            db, MappingCreate(question_id=q["question_id"], answer_id=a["answer_id"],
                              relevance_note=note, priority=priority)
        )

    q_differ = question("What should I do if physical stock differs from the system?")
    q_receive = question("How do I receive material into the store?")
    q_approve = question("Who can approve a stock transaction?")
    q_issue = question("How do I issue material to production?")
    q_ai = question("Can AI change stock or approve transactions?")
    q_thread = question("How should sewing thread be stored?")

    a_differ = answer(
        "Record a physical count and submit a stock correction request for Inventory Manager approval.",
        "PROCEDURE", correction_sop,
    )
    a_differ2 = answer(
        "The Inventory Officer counts the stock and the Inventory Manager reviews the count. "
        "If there is a difference, the manager can create a stock correction that still needs approval.",
        "PROCEDURE", count_policy,
    )
    a_receive = answer(
        "Check the delivery against the supplier challan, record the lot number and colour, "
        "then submit a goods receipt in Store Transactions. Stock increases only after the "
        "Inventory Manager approves it.",
        "PROCEDURE", receipt_sop,
    )
    a_approve = answer(
        "Only the Inventory Manager can approve or reject stock transactions and review physical counts.",
        "POLICY", approval_policy,
    )
    a_issue = answer(
        "Confirm the production batch requirement and available usable stock, then submit an issue "
        "request. Usable stock reduces only after the Inventory Manager approves it.",
        "PROCEDURE", issue_sop,
    )
    a_ai = answer(
        "No. AI agents analyze data and give recommendations only. They cannot approve transactions "
        "or change stock.",
        "SHORT_ANSWER", approval_policy,
    )
    # Draft answer: kept out of retrieval until the manager approves it.
    a_thread = answer(
        "Store sewing thread cones away from direct sunlight and humidity.",
        "SHORT_ANSWER", draft_manual, approve=False,
    )

    link(q_differ, a_differ, "Primary answer from the correction SOP", 10)
    link(q_differ, a_differ2, "Policy context from the count policy", 5)
    link(q_receive, a_receive, "Goods receipt steps", 10)
    link(q_approve, a_approve, "Approval authority policy", 10)
    link(q_issue, a_issue, "Issue steps", 10)
    link(q_ai, a_ai, "AI limits", 10)
    link(q_thread, a_thread, "Draft guidance, awaiting approval", 10)

    print("Knowledge Base: 6 sources (5 approved, 1 draft), 6 questions, "
          "7 answers (6 approved, 1 draft), 7 mappings")


def main() -> None:
    with psycopg.connect(conninfo(), autocommit=True, row_factory=psycopg.rows.dict_row) as db:
        admin = load_user(db, settings.seed_admin_username, "ADMIN")
        manager = load_user(db, settings.seed_manager_username, "INVENTORY_MANAGER")
        officer = load_user(db, settings.seed_officer_username, "INVENTORY_OFFICER")
        items = load_items(db)
        del admin  # loaded to confirm all seed accounts exist

        _counters.clear()
        reset_transactional_data(db)
        seed_stock(db, officer, manager, items)
        seed_knowledge(db, manager)

        print("\nFinal usable stock:")
        for row in stock_service.list_stock_rows(db, include_inactive=False):
            flag = "LOW" if float(row["usable_stock"]) < float(row["minimum_stock"]) else "ok"
            print(
                f"  {row['item_code']}  {row['item_name']}: {float(row['usable_stock']):g} "
                f"{row['unit']} (minimum {float(row['minimum_stock']):g}) [{flag}]"
            )
    print("\nDemo data ready.")


if __name__ == "__main__":
    main()
