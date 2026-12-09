"""Every operation group of the runtime store, composed into one class."""

from .store_maintenance import MaintenanceMixin
from .store_task_records import TaskRecordsMixin
from .store_task_control import TaskControlMixin
from .store_rounds import RoundsMixin
from .store_intents import IntentsMixin
from .store_approval_gate import ApprovalGateMixin
from .store_approval_decisions import ApprovalDecisionsMixin
from .store_leases import LeasesMixin
from .store_result_checks import ResultChecksMixin
from .store_writeback import WritebackMixin
from .store_reads import ReadsMixin
from .store_disclosure import DisclosureMixin


class StoreOperations(
    MaintenanceMixin,
    TaskRecordsMixin,
    TaskControlMixin,
    RoundsMixin,
    IntentsMixin,
    ApprovalGateMixin,
    ApprovalDecisionsMixin,
    LeasesMixin,
    ResultChecksMixin,
    WritebackMixin,
    ReadsMixin,
    DisclosureMixin,
):
    pass
