"""Role names and the roles allowed for each kind of action.

Permissions are enforced by FastAPI dependencies, not only by the UI.
"""

ADMIN = "ADMIN"
INVENTORY_MANAGER = "INVENTORY_MANAGER"
INVENTORY_OFFICER = "INVENTORY_OFFICER"

ALL_ROLES = (ADMIN, INVENTORY_MANAGER, INVENTORY_OFFICER)

# Item master data: Admin and Inventory Manager can change it; all roles can read.
ITEM_WRITE_ROLES = (ADMIN, INVENTORY_MANAGER)

# Stock transactions: the Inventory Manager is the only final approver.
APPROVER_ROLES = (INVENTORY_MANAGER,)

# Physical stock counts: officer records, manager reviews.
COUNT_CREATE_ROLES = (INVENTORY_OFFICER, INVENTORY_MANAGER)
COUNT_REVIEW_ROLES = (INVENTORY_MANAGER,)

# Knowledge Base governance.
KB_WRITE_ROLES = (ADMIN, INVENTORY_MANAGER)
KB_APPROVE_ROLES = (INVENTORY_MANAGER,)

# Transaction types each role may submit for approval.
OFFICER_TRANSACTION_TYPES = ("RECEIPT", "ISSUE", "RETURN", "ADJUSTMENT_IN", "ADJUSTMENT_OUT")
MANAGER_TRANSACTION_TYPES = (
    "OPENING", "RECEIPT", "ISSUE", "RETURN", "ADJUSTMENT_IN", "ADJUSTMENT_OUT",
)
