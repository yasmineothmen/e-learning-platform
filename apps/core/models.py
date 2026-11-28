from django.db import models


class PlatformSettings(models.Model):
    """Paramètres globaux de la plateforme (une seule ligne, modifiable par l'administrateur)."""

    name = models.CharField("Nom de la plateforme", max_length=60, default="Cursus")
    welcome_message = models.CharField(
        "Message d'accueil", max_length=200, blank=True,
        default="Apprenez à votre rythme, suivez votre progression.",
    )
    allow_registration = models.BooleanField("Autoriser l'inscription des étudiants", default=True)
    allow_self_enrollment = models.BooleanField("Autoriser l'inscription libre aux cours", default=True)

    class Meta:
        verbose_name = "Paramètres de la plateforme"
        verbose_name_plural = "Paramètres de la plateforme"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return self.name
