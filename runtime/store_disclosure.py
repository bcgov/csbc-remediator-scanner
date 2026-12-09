"""Recording who accepted the launch disclosure, as a task event."""


class DisclosureMixin:
    def record_disclosure(self, task_id, executor_name):
        with self.transaction():
            self._event(task_id, "disclosure", f"Disclosure accepted by {executor_name}.")
