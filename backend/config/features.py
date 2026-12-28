"""Which plan features are switched on.

Two things can lock a feature: the DSP_LOCKED_FEATURES list (comma separated, for trying the locked look) and the signed licence from the developer's server
(see dsp_licence). With no licence at all and none required, everything stays on."""
import os


def allowed(key: str) -> bool:
    locked = {k.strip() for k in os.environ.get("DSP_LOCKED_FEATURES", "").split(",") if k.strip()}
    if key in locked:
        return False
    from django.conf import settings
    if "dsp_licence.django_app" in settings.INSTALLED_APPS:
        from dsp_licence.django_app import service
        return service.allowed(key)
    return True
