"""Models for the e-Boekhouden SDK."""

from eboekhouden.models.administration import AdministrationList, AdministrationListItem
from eboekhouden.models.base import EBoekhoudenModel, PaginatedResponse
from eboekhouden.models.cost_center import (
    CostCenter,
    CostCenterCreateResponse,
    CostCenterList,
    CostCenterResponse,
    CreateCostCenter,
)
from eboekhouden.models.email_template import EmailTemplateList, EmailTemplateListItem
from eboekhouden.models.enums import (
    Gender,
    InExVat,
    LedgerCategory,
    MandateType,
    MutationType,
    RelationType,
    VatCode,
)
from eboekhouden.models.invoice import (
    CreatedInvoice,
    CreateInvoice,
    CreateInvoiceDebit,
    CreateInvoiceEmail,
    CreateInvoiceItem,
    CreateInvoiceMutation,
    Invoice,
    InvoiceItem,
    InvoiceList,
    InvoiceListItem,
)
from eboekhouden.models.invoice_template import (
    InvoiceTemplateList,
    InvoiceTemplateListItem,
)
from eboekhouden.models.ledger import (
    CreateLedger,
    Ledger,
    LedgerBalance,
    LedgerBalanceList,
    LedgerList,
    LedgerListItem,
    PatchLedger,
)
from eboekhouden.models.member import (
    CreatedMember,
    CreateMember,
    Member,
    MemberList,
    MemberListItem,
)
from eboekhouden.models.mutation import (
    CreatedMutation,
    CreateMutation,
    CreateMutationRow,
    Mutation,
    MutationList,
    MutationListItem,
    MutationRow,
    OutstandingInvoice,
    OutstandingInvoicesList,
    VatAmount,
)
from eboekhouden.models.product import (
    CreatedProduct,
    CreateProduct,
    PatchProduct,
    Product,
    ProductGroup,
    ProductGroupList,
    ProductList,
    ProductListItem,
)
from eboekhouden.models.relation import (
    CreatedRelation,
    CreateRelation,
    PatchRelation,
    Relation,
    RelationList,
    RelationListItem,
)
from eboekhouden.models.session import SessionRequest, SessionResponse
from eboekhouden.models.unit import Unit, UnitList

__all__ = [
    # Base
    "EBoekhoudenModel",
    "PaginatedResponse",
    # Enums
    "Gender",
    "InExVat",
    "LedgerCategory",
    "MandateType",
    "MutationType",
    "RelationType",
    "VatCode",
    # Session
    "SessionRequest",
    "SessionResponse",
    # Administration
    "AdministrationListItem",
    "AdministrationList",
    # Cost Center
    "CostCenter",
    "CostCenterResponse",
    "CreateCostCenter",
    "CostCenterList",
    "CostCenterCreateResponse",
    # Email Template
    "EmailTemplateListItem",
    "EmailTemplateList",
    # Invoice Template
    "InvoiceTemplateListItem",
    "InvoiceTemplateList",
    # Ledger
    "Ledger",
    "LedgerListItem",
    "LedgerList",
    "LedgerBalance",
    "LedgerBalanceList",
    "CreateLedger",
    "PatchLedger",
    # Relation
    "Relation",
    "RelationListItem",
    "RelationList",
    "CreateRelation",
    "PatchRelation",
    "CreatedRelation",
    # Invoice
    "Invoice",
    "InvoiceItem",
    "InvoiceListItem",
    "InvoiceList",
    "CreateInvoice",
    "CreateInvoiceItem",
    "CreateInvoiceEmail",
    "CreateInvoiceDebit",
    "CreateInvoiceMutation",
    "CreatedInvoice",
    # Mutation
    "Mutation",
    "MutationRow",
    "MutationListItem",
    "MutationList",
    "CreateMutation",
    "CreateMutationRow",
    "CreatedMutation",
    "OutstandingInvoice",
    "OutstandingInvoicesList",
    "VatAmount",
    # Product
    "Product",
    "ProductListItem",
    "ProductList",
    "CreateProduct",
    "PatchProduct",
    "CreatedProduct",
    "ProductGroup",
    "ProductGroupList",
    # Member
    "Member",
    "MemberListItem",
    "MemberList",
    "CreateMember",
    "CreatedMember",
    # Unit
    "Unit",
    "UnitList",
]
