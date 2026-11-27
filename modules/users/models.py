from django.db import models
from django.utils import timezone


class User(models.Model):
    id = models.BigAutoField(primary_key=True)
    email = models.TextField()
    password = models.TextField(db_column="password_hash")
    current_lvl = models.CharField(max_length=2, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False

    @property
    def is_active(self) -> bool:
        return True

    def get_username(self) -> str:
        return self.email

    def __str__(self) -> str:
        return self.email

    class Meta:
        managed = False
        db_table = "users"
