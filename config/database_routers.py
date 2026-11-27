from django.db import connections


class ExistingSchemaRouter:
    unmanaged_on_postgres = {
        "assistant": {"chatsession", "chatmessage"},
        "learning": {"scenario", "exercise", "exerciseattempt"},
    }

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if model_name is None:
            return None
        if (
            app_label in self.unmanaged_on_postgres
            and model_name in self.unmanaged_on_postgres[app_label]
            and connections[db].vendor == "postgresql"
        ):
            return False
        return None
