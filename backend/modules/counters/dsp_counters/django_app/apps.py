import os
import sys

from django.apps import AppConfig


class CountersConfig(AppConfig):
    name = "dsp_counters.django_app"
    label = "counters"

    def ready(self):
        """When the shop's server starts (not for tests or one-off commands), follow the "use a name" setting."""
        from . import conf, mdns
        serving = "runserver" in sys.argv and (os.environ.get("RUN_MAIN") == "true" or "--noreload" in sys.argv)
        if conf.get("MDNS", True) and (serving or conf.get("MDNS_FORCE", False)):
            mdns.start(int(conf.get("WEB_PORT", 3010)), int(conf.get("MDNS_EVERY", 20)))
