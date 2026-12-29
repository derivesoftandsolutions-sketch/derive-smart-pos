from django.http import JsonResponse

from . import service, service_job as sj
from .service import OilError
from .views import _body, _ctx
from .views_pack import _NF, _view


@_view(["GET", "POST"])
def rates(request):
    if request.method == "POST":
        actor, ip = _ctx(request)
        return JsonResponse({"rate": sj.rate_dict(sj.save_rate(actor, _body(request), None, ip))}, status=201)
    service.require_on()
    return JsonResponse({"items": sj.list_rates()})


@_view(["PATCH"])
def rate(request, pk):
    r = sj.get_rate(pk)
    if r is None:
        return _NF("rate")
    actor, ip = _ctx(request)
    return JsonResponse({"rate": sj.rate_dict(sj.save_rate(actor, _body(request), r, ip))})


@_view(["GET", "POST"])
def jobs(request):
    if request.method == "POST":
        actor, ip = _ctx(request)
        return JsonResponse({"job": sj.job_dict(sj.create_job(actor, _body(request), ip))}, status=201)
    service.require_on()
    g = request.GET
    try:
        return JsonResponse(sj.list_jobs(state=g.get("state", ""), q=g.get("q", ""), limit=min(200, max(1, int(g.get("limit", "50")))), offset=max(0, int(g.get("offset", "0")))))
    except ValueError:
        raise OilError("BAD_PAGE", "Bad page numbers.") from None


def _step(name):
    @_view(["POST"])
    def run(request, pk):
        j = sj.get_job(pk)
        if j is None:
            return _NF("job")
        actor, ip = _ctx(request)
        fn = getattr(sj, name)
        out = fn(actor, j, ip) if name == "cancel_job" else fn(actor, j, _body(request), ip)
        return JsonResponse({"job": sj.job_dict(out)})
    return run


job_press, job_deliver, job_cancel = _step("press_job"), _step("deliver_job"), _step("cancel_job")
