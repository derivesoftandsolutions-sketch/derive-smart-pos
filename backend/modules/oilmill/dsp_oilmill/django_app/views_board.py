import datetime

from django.http import JsonResponse

from . import service, service_board as sb
from .service import OilError
from .views import _body, _ctx
from .views_pack import _view


@_view(["GET", "POST"])
def board(request):
    if request.method == "POST":
        actor, ip = _ctx(request)
        return JsonResponse({"price": sb.set_board_price(actor, _body(request), ip)}, status=201)
    service.require_on()
    return JsonResponse({"items": sb.list_board()})


@_view(["GET"])
def board_history(request, pk):
    service.require_on()
    return JsonResponse({"items": sb.board_history(pk)})


@_view(["POST"])
def loose_quote(request):
    return JsonResponse(sb.loose_quote(_body(request)))


@_view(["GET"])
def report(request):
    try:
        today = datetime.date.today()
        a = datetime.date.fromisoformat(request.GET.get("from") or today.replace(day=1).isoformat())
        b = datetime.date.fromisoformat(request.GET.get("to") or today.isoformat())
    except ValueError:
        raise OilError("BAD_DATE", "Dates look like 2026-12-31.") from None
    if b < a or (b - a).days > 400:
        raise OilError("BAD_DATE", "Pick a range of up to 400 days, with the end after the start.")
    return JsonResponse(sb.report(a, b))
