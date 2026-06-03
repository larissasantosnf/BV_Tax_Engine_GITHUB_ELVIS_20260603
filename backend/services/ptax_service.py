from __future__ import annotations

import calendar
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
import json
from typing import Any, Callable
from urllib.parse import urlencode
from urllib.request import Request, urlopen


PTAX_BASE_URL = "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata"


@dataclass(frozen=True)
class PtaxQuote:
    status: str
    month: int
    year: int
    currency: str
    target_date: str
    quote_date: str | None = None
    buy_rate: float | None = None
    sell_rate: float | None = None
    bulletin_type: str | None = None
    quote_datetime: str | None = None
    source: str = PTAX_BASE_URL
    request_url: str | None = None
    fallback_days_used: int | None = None
    error: str | None = None
    fallback_manual_required: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PtaxService:
    def __init__(
        self,
        base_url: str = PTAX_BASE_URL,
        http_get_json: Callable[[str, int], dict[str, Any]] | None = None,
        timeout_seconds: int = 20,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.http_get_json = http_get_json or self._http_get_json
        self.timeout_seconds = timeout_seconds

    def get_month_end_quote(self, month: int, year: int, currency: str = "USD", fallback_days: int = 7) -> PtaxQuote:
        self._validate_period(month, year, fallback_days)
        currency = (currency or "USD").upper().strip()
        target = last_business_day_of_month(year, month)
        start = target - timedelta(days=fallback_days)
        url = self._cotacao_moeda_periodo_url(currency, start, target)

        try:
            payload = self.http_get_json(url, self.timeout_seconds)
        except Exception as exc:
            return PtaxQuote(
                status="PTAX_API_UNAVAILABLE",
                month=month,
                year=year,
                currency=currency,
                target_date=target.isoformat(),
                request_url=url,
                error=str(exc),
                fallback_manual_required=True,
            )

        items = payload.get("value") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            return PtaxQuote(
                status="PTAX_API_UNAVAILABLE",
                month=month,
                year=year,
                currency=currency,
                target_date=target.isoformat(),
                request_url=url,
                error="Resposta da API sem lista 'value'.",
                fallback_manual_required=True,
            )

        quote = latest_quote_on_or_before(items, target)
        if quote is None:
            return PtaxQuote(
                status="PTAX_NOT_FOUND",
                month=month,
                year=year,
                currency=currency,
                target_date=target.isoformat(),
                request_url=url,
                fallback_manual_required=True,
            )

        quote_date = parse_bcb_datetime(quote.get("dataHoraCotacao"))
        fallback_days_used = (target - quote_date.date()).days if quote_date else None
        return PtaxQuote(
            status="PTAX_OK",
            month=month,
            year=year,
            currency=currency,
            target_date=target.isoformat(),
            quote_date=quote_date.date().isoformat() if quote_date else None,
            buy_rate=_to_float(quote.get("cotacaoCompra")),
            sell_rate=_to_float(quote.get("cotacaoVenda")),
            bulletin_type=quote.get("tipoBoletim"),
            quote_datetime=quote.get("dataHoraCotacao"),
            source=self.base_url,
            request_url=url,
            fallback_days_used=fallback_days_used,
            fallback_manual_required=False,
        )

    def _cotacao_moeda_periodo_url(self, currency: str, start: date, end: date) -> str:
        path = f"{self.base_url}/CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
        query = urlencode({
            "@moeda": f"'{currency}'",
            "@dataInicial": f"'{format_bcb_date(start)}'",
            "@dataFinalCotacao": f"'{format_bcb_date(end)}'",
            "$top": "100",
            "$format": "json",
        })
        return f"{path}?{query}"

    @staticmethod
    def _http_get_json(url: str, timeout_seconds: int) -> dict[str, Any]:
        request = Request(url, headers={"Accept": "application/json", "User-Agent": "BV-Tax-Engine/ptax-checkpoint"})
        with urlopen(request, timeout=timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))

    @staticmethod
    def _validate_period(month: int, year: int, fallback_days: int) -> None:
        if month < 1 or month > 12:
            raise ValueError("mes deve estar entre 1 e 12")
        if year < 1900:
            raise ValueError("ano invalido")
        if fallback_days < 0:
            raise ValueError("fallback_days nao pode ser negativo")


def last_business_day_of_month(year: int, month: int) -> date:
    last_day = date(year, month, calendar.monthrange(year, month)[1])
    while last_day.weekday() >= 5:
        last_day -= timedelta(days=1)
    return last_day


def latest_quote_on_or_before(items: list[dict[str, Any]], target: date) -> dict[str, Any] | None:
    dated: list[tuple[datetime, dict[str, Any]]] = []
    for item in items:
        quote_datetime = parse_bcb_datetime(item.get("dataHoraCotacao"))
        if quote_datetime and quote_datetime.date() <= target:
            dated.append((quote_datetime, item))
    if not dated:
        return None
    dated.sort(key=lambda pair: pair[0])
    return dated[-1][1]


def parse_bcb_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def format_bcb_date(value: date) -> str:
    return value.strftime("%m-%d-%Y")


def _to_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return float(value)
