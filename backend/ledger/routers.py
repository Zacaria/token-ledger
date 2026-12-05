def database(app_label):
    return "shared" if app_label == "shared" else "default"


class SharedRouter:
    def db_for_read(self, model, **hints):
        return database(model._meta.app_label)

    db_for_write = db_for_read

    def allow_migrate(self, db, app_label, **hints):
        return db == database(app_label)
