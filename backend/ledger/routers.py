class SharedRouter:
    def db_for_read(self, model, **hints):
        return "shared" if model._meta.app_label == "shared" else "default"

    def db_for_write(self, model, **hints):
        return "shared" if model._meta.app_label == "shared" else "default"

    def allow_migrate(self, db, app_label, **hints):
        return db == ("shared" if app_label == "shared" else "default")
